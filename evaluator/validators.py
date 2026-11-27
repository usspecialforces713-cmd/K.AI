from __future__ import annotations

import ast
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ERRORS = {
    "GOOD",
    "INVALID_SYNTAX",
    "INCOMPLETE_OUTPUT",
    "WRONG_LANGUAGE",
    "MIXED_LANGUAGE",
    "TASK_NOT_FULFILLED",
    "IRRELEVANT_CONTENT",
    "HALLUCINATED_CODE",
    "CONTEXT_CONTAMINATION",
    "MISSING_REQUIRED_ELEMENT",
    "RUNTIME_ERROR",
    "SECURITY_ERROR",
    "UNKNOWN",
}

CONTAMINATION_MARKERS = (
    "Debug.LogErrorSettings",
    "MembedderTest",
    "Playable or or",
    "Traceback (most recent call last)",
    "step 200000 |",
    "enable_nested_tensor",
)
LANGUAGE_MARKERS = {
    "Python": (
        r"<\?php",
        r"\bfunction\s+\w+\s*\(",
        r"\b(?:const|let|var)\s+[\w$]+\s*=",
        r"^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM)\b",
        r"<(?:html|div|button|p|h[1-6])\b",
    ),
    "JavaScript": (
        r"<\?php",
        r"\bdef\s+\w+\s*\(",
        r"^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM)\b",
        r"<(?:html|div|button|p|h[1-6])\b",
        r"(?m)^\s*(?:[.#][\w-]+|body|html)\s*\{[^}]*\b(?:color|margin|padding)\s*:",
    ),
    "PHP": (
        r"\bdef\s+\w+\s*\([^)]*\)\s*:",
        r"\b(?:const|let|var)\s+[\w$]+\s*=",
        r"^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM)\b",
        r"<(?:html|div|button|p|h[1-6])\b",
        r"(?m)^\s*(?:[.#][\w-]+|body|html)\s*\{[^}]*\b(?:color|margin|padding)\s*:",
    ),
    "HTML": (
        r"\bdef\s+\w+\s*\(",
        r"<\?php",
        r"^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM)\b",
        r"\b(?:const|let|var)\s+[\w$]+\s*=",
        r"\bfunction\s+\w+\s*\([^)]*\)\s*\{",
    ),
    "CSS": (
        r"\bdef\s+\w+\s*\(",
        r"<\?php",
        r"^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+|DELETE\s+FROM)\b",
        r"<(?:html|div|button|p|h[1-6])\b",
        r"\b(?:const|let|var)\s+[\w$]+\s*=",
    ),
    "SQL": (
        r"\bdef\s+\w+\s*\(",
        r"<\?php",
        r"<(?:html|div|button|p|h[1-6])\b",
        r"\b(?:const|let|var)\s+[\w$]+\s*=",
        r"(?m)^\s*(?:[.#][\w-]+|body|html)\s*\{[^}]*\b(?:color|margin|padding)\s*:",
    ),
}


def _deduplicate(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


def _html_unclosed_tags(source: str) -> list[str]:
    class StructureParser(HTMLParser):
        void_tags = {
            "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
            "meta", "param", "source", "track", "wbr",
        }

        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.stack: list[str] = []
            self.errors: list[str] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag not in self.void_tags:
                self.stack.append(tag)

        def handle_endtag(self, tag: str) -> None:
            if tag in self.stack:
                while self.stack:
                    current = self.stack.pop()
                    if current == tag:
                        break
            else:
                self.errors.append(tag)

    parser = StructureParser()
    parser.feed(source)
    parser.close()
    return parser.errors + parser.stack


def _css_parse(source: str) -> tuple[bool, list[tuple[str, str, str]]]:
    cleaned = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    if cleaned.count("{") != cleaned.count("}") or cleaned.count("{") == 0:
        return False, []
    declarations: list[tuple[str, str, str]] = []
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", cleaned, flags=re.DOTALL):
        selector = match.group(1).strip()
        if not selector:
            return False, []
        body = match.group(2).strip()
        for declaration in body.split(";"):
            declaration = declaration.strip()
            if not declaration:
                continue
            if ":" not in declaration:
                return False, []
            prop, value = declaration.split(":", 1)
            if not prop.strip() or not value.strip():
                return False, []
            declarations.append((selector, prop.strip().lower(), value.strip()))
    return bool(declarations), declarations


def _sql_execute(source: str) -> tuple[bool, list[str], str | None]:
    statements = re.findall(r"[^;]+;", source)
    trailing = source[source.rfind(";") + 1 :].strip() if ";" in source else source.strip()
    if trailing:
        statements.append(trailing)
    statements = [statement.strip() for statement in statements if statement.strip()]
    if not statements:
        return False, [], "No SQL statement"
    try:
        connection = sqlite3.connect(":memory:")
        connection.enable_load_extension(False)
        forbidden = {
            sqlite3.SQLITE_ATTACH,
            sqlite3.SQLITE_DETACH,
            sqlite3.SQLITE_PRAGMA,
        }

        def authorize(action: int, arg1: str | None, arg2: str | None, db: str | None, trigger: str | None) -> int:
            return sqlite3.SQLITE_DENY if action in forbidden else sqlite3.SQLITE_OK

        connection.set_authorizer(authorize)
        remaining = 100_000

        def progress() -> int:
            nonlocal remaining
            remaining -= 1
            return int(remaining <= 0)

        connection.set_progress_handler(progress, 1_000)
        tables: list[str] = []
        for statement in statements:
            cursor = connection.execute(statement)
            if cursor.description:
                tables.extend(str(row[0]) for row in cursor.fetchall())
        connection.close()
        return True, tables, None
    except sqlite3.Error as error:
        return False, [], str(error)


def _runtime_command(name: str) -> str | None:
    """Find a language runtime, including a local XAMPP PHP install on Windows."""
    override = os.environ.get(f"{name.upper()}_BINARY")
    if override and Path(override).is_file():
        return override
    found = shutil.which(name)
    if found:
        return found
    if name == "php":
        candidates = [Path(r"C:\xampp\php\php.exe")]
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidates.append(Path(program_files) / "php" / "php.exe")
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)
    return None


def _syntax(language: str, source: str) -> tuple[bool | None, str | None]:
    try:
        if language == "Python":
            ast.parse(source)
            return True, None
        if language == "HTML":
            parser = HTMLParser(convert_charrefs=True)
            parser.feed(source)
            parser.close()
            return not _html_unclosed_tags(source), None
        if language == "CSS":
            valid, _ = _css_parse(source)
            return valid, None if valid else "Unbalanced or invalid CSS rule"
        if language == "SQL":
            valid, _, message = _sql_execute(source)
            return valid, message
        executable = "node" if language == "JavaScript" else "php"
        command = _runtime_command(executable)
        if command is None:
            return None, f"{executable} runtime unavailable; syntax was not checked"
        suffix = ".js" if language == "JavaScript" else ".php"
        with tempfile.TemporaryDirectory(prefix="codeforge-syntax-") as directory:
            path = Path(directory) / f"candidate{suffix}"
            path.write_text(source, encoding="utf-8")
            args = (
                [command, "--check", str(path)]
                if language == "JavaScript"
                else [command, "-l", str(path)]
            )
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                check=False,
            )
            return result.returncode == 0, result.stderr.strip() or result.stdout.strip()
    except (SyntaxError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)


def _required_strings(checks: dict[str, Any], name: str) -> list[str]:
    values = checks.get(name, [])
    if isinstance(values, str):
        return [values]
    return [value for value in values if isinstance(value, str)] if isinstance(values, list) else []


def _task_check(case: dict[str, Any], source: str) -> tuple[bool | None, list[str]]:
    checks = case.get("checks", {})
    if not isinstance(checks, dict):
        checks = {}
    errors: list[str] = []
    folded = source.casefold()
    language = case["language"]

    for token in _required_strings(checks, "required_tokens"):
        if token.casefold() not in folded:
            errors.append("MISSING_REQUIRED_ELEMENT")

    if language in {"Python", "JavaScript", "PHP"}:
        functions = _required_strings(checks, "required_functions")
        if functions:
            if language == "Python":
                try:
                    tree = ast.parse(source)
                    defined = {
                        node.name for node in ast.walk(tree)
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    }
                except SyntaxError:
                    defined = set()
            else:
                defined = set(
                    re.findall(
                        r"(?:function\s+|(?:const|let|var)\s+)([A-Za-z_$][\w$]*)",
                        source,
                    )
                )
            if any(function not in defined for function in functions):
                errors.append("TASK_NOT_FULFILLED")

    elif language == "HTML":
        required_elements = checks.get("required_elements", [])
        if isinstance(required_elements, list):
            for element in required_elements:
                if isinstance(element, str):
                    tag, text = element, ""
                elif isinstance(element, dict):
                    tag = element.get("tag", "")
                    text = element.get("text", "")
                else:
                    continue
                if not isinstance(tag, str) or not re.search(
                    rf"<{re.escape(tag)}\b", source, flags=re.IGNORECASE
                ):
                    errors.append("MISSING_REQUIRED_ELEMENT")
                elif isinstance(text, str) and text and text.casefold() not in folded:
                    errors.append("TASK_NOT_FULFILLED")

    elif language == "CSS":
        valid_css, declarations = _css_parse(source)
        selectors = _required_strings(checks, "required_selectors")
        if any(
            selector.casefold() not in [item[0].casefold() for item in declarations]
            for selector in selectors
        ):
            errors.append("MISSING_REQUIRED_ELEMENT")
        required_declarations = checks.get("required_declarations", [])
        if isinstance(required_declarations, list):
            for declaration in required_declarations:
                if not isinstance(declaration, dict):
                    continue
                selector = declaration.get("selector")
                prop = declaration.get("property")
                value = declaration.get("value")
                if isinstance(prop, str) and not any(
                    (not selector or selector.casefold() == found_selector.casefold())
                    and prop.casefold() == found_prop
                    and (
                        not isinstance(value, str)
                        or value.casefold() in found_value.casefold()
                    )
                    for found_selector, found_prop, found_value in declarations
                ):
                    errors.append("TASK_NOT_FULFILLED")
        if selectors or required_declarations:
            pass
        elif not valid_css:
            errors.append("TASK_NOT_FULFILLED")

    elif language == "SQL":
        valid_sql, _, _ = _sql_execute(source)
        for table in _required_strings(checks, "required_tables"):
            if not re.search(
                rf"\b(?:TABLE\s+)?{re.escape(table)}\b",
                source,
                flags=re.IGNORECASE,
            ):
                errors.append("MISSING_REQUIRED_ELEMENT")
        for column in _required_strings(checks, "required_columns"):
            if not re.search(rf"\b{re.escape(column)}\b", source, flags=re.IGNORECASE):
                errors.append("MISSING_REQUIRED_ELEMENT")
        if not checks and not valid_sql:
            errors.append("TASK_NOT_FULFILLED")

    if errors:
        return False, _deduplicate(errors)
    if checks:
        return True, []
    return None, []


def _detect_languages(source: str) -> list[str]:
    matches: list[str] = []
    if re.search(r"\bdef\s+[A-Za-z_][\w_]*\s*\(|\bimport\s+[A-Za-z_][\w.]*\b|^\s*from\s+[A-Za-z_][\w.]*\s+import\s+", source, flags=re.MULTILINE):
        matches.append("Python")
    js_declaration = re.search(
        r"\b(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*=|=>", source
    )
    js_function = re.search(r"\bfunction\s+[A-Za-z_$][\w$]*\s*\(", source)
    looks_like_php = re.search(r"<\?php|\$[A-Za-z_]\w*", source)
    if js_declaration or (js_function and not looks_like_php):
        matches.append("JavaScript")
    if re.search(r"<\?php|\$[A-Za-z_][\w]*|\becho\s+['\"]|->", source):
        matches.append("PHP")
    if re.search(r"<\s*(?:html|div|button|p|h[1-6]|form|img|nav|table|section|footer)\b|</?[A-Za-z][^>]*>", source, flags=re.IGNORECASE):
        matches.append("HTML")
    if re.search(r"(?m)^\s*(?:[.#]?[A-Za-z_-]+|body|html|a|p|div|button|h1|nav)\s*\{[^}]*\b(?:color|margin|padding|display|background|font-size|border-radius|text-align)\s*:", source, flags=re.IGNORECASE) or re.search(r"\b(?:color|margin|padding|display|background|font-size|border-radius|text-align)\s*:", source, flags=re.IGNORECASE):
        matches.append("CSS")
    if re.search(r"(?im)^\s*(?:SELECT|CREATE\s+TABLE|INSERT\s+INTO|UPDATE|DELETE\s+FROM|ALTER\s+TABLE|JOIN|COUNT\s*\()", source):
        matches.append("SQL")
    return _deduplicate(matches)


def validate_output(case: dict[str, Any], output: str) -> dict[str, Any]:
    errors: list[str] = []
    normalized = output.strip()
    source = re.sub(r"^\s*```[A-Za-z0-9_-]*\s*|\s*```\s*$", "", normalized)
    if not source:
        return {
            "correct": False,
            "score": 0.0,
            "errors": ["INCOMPLETE_OUTPUT", "TASK_NOT_FULFILLED"],
            "syntax": False,
            "task_fulfillment": False,
            "relevance": False,
            "completeness": False,
            "behavioral_correctness": None,
            "syntax_message": "Empty output",
            "expected_language": case.get("language"),
            "detected_languages": [],
            "syntax_valid": False,
            "task_fulfilled": False,
            "complete": False,
            "result": "FAIL",
        }

    if any(marker.casefold() in source.casefold() for marker in CONTAMINATION_MARKERS):
        errors.append("CONTEXT_CONTAMINATION")
        errors.append("IRRELEVANT_CONTENT")
    language = case["language"]
    wrong_language_markers = LANGUAGE_MARKERS[language]
    detected_languages = [
        candidate
        for candidate in _detect_languages(source)
        if candidate != language
    ]
    if any(re.search(marker, source, flags=re.IGNORECASE) for marker in wrong_language_markers):
        errors.append("WRONG_LANGUAGE")
    if detected_languages:
        errors.append("MIXED_LANGUAGE")
        errors.append("IRRELEVANT_CONTENT")
    if _has_obvious_unsafe_construct(language, source):
        errors.append("SECURITY_ERROR")

    syntax, syntax_message = _syntax(language, source)
    if syntax is False:
        errors.append("INVALID_SYNTAX")
    elif syntax is None:
        errors.append("UNKNOWN")

    task_result, task_errors = _task_check(case, source)
    errors.extend(task_errors)
    if task_result is False:
        errors.append("TASK_NOT_FULFILLED")
    elif task_result is None:
        errors.append("UNKNOWN")

    relevant = not any(
        error in errors
        for error in {"WRONG_LANGUAGE", "MIXED_LANGUAGE", "CONTEXT_CONTAMINATION", "SECURITY_ERROR"}
    )
    if "SECURITY_ERROR" in errors and task_result is not False:
        task_result = False
        errors.append("TASK_NOT_FULFILLED")
    if syntax is False and not relevant:
        errors.append("IRRELEVANT_CONTENT")
    if not relevant:
        errors.append("IRRELEVANT_CONTENT")
    complete = not source.rstrip().endswith(("...", "…", "TODO", "pass # TODO"))
    if not complete:
        errors.append("INCOMPLETE_OUTPUT")
    behavioral = None
    if case["validation_type"] == "syntax_and_behavior":
        behavior = case.get("checks", {}).get("behavior")
        if isinstance(behavior, dict) and behavior.get("type") == "static_addition":
            behavioral = _has_binary_addition_function(source, case)
            if behavioral is False:
                errors.append("TASK_NOT_FULFILLED")

    result_score = {
        "syntax": 1.0 if syntax is True else 0.0 if syntax is False else None,
        "task_fulfillment": (
            1.0 if task_result is True else 0.0 if task_result is False else None
        ),
        "relevance": 1.0 if relevant else 0.0,
        "completeness": 1.0 if complete else 0.0,
        "behavioral_correctness": (
            1.0 if behavioral is True else 0.0 if behavioral is False else None
        ),
    }
    if detected_languages:
        result_score["relevance"] = 0.0
    correct = (
        syntax is True
        and task_result is True
        and relevant
        and complete
        and behavioral is not False
    )
    if correct:
        errors = []
    if not errors:
        errors.append("GOOD")
    final_errors = _deduplicate(errors)
    syntax_valid = bool(syntax is True)
    task_fulfilled = bool(task_result is True)
    result_value = "PASS" if correct else "FAIL"
    return {
        "correct": correct,
        "score": 1.0 if correct else 0.0,
        "errors": final_errors,
        **result_score,
        "syntax_message": syntax_message,
        "expected_language": case.get("language"),
        "detected_languages": _deduplicate(detected_languages),
        "syntax_valid": syntax_valid,
        "task_fulfilled": task_fulfilled,
        "complete": bool(complete),
        "result": result_value,
    }


def _has_obvious_unsafe_construct(language: str, source: str) -> bool:
    if language == "Python":
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return False
        return any(
            (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id in {"eval", "exec", "__import__"})
            or (isinstance(node, ast.Import) and any(
                alias.name.split(".")[0] in {"subprocess", "socket", "ctypes"}
                for alias in node.names
            ))
            or (isinstance(node, ast.ImportFrom) and node.module
                and node.module.split(".")[0] in {"subprocess", "socket", "ctypes"})
            for node in ast.walk(tree)
        )
    if language == "JavaScript":
        return bool(re.search(r"\beval\s*\(|\bnew\s+Function\s*\(", source))
    if language == "PHP":
        return bool(re.search(r"\beval\s*\(|\b(?:shell_exec|passthru|system)\s*\(|`[^`]+`", source))
    return False


def _has_binary_addition_function(source: str, case: dict[str, Any]) -> bool | None:
    if case["language"] != "Python":
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    required = set(_required_strings(case.get("checks", {}), "required_functions"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or (required and node.name not in required):
            continue
        arguments = {argument.arg for argument in node.args.args}
        if len(arguments) < 2:
            continue
        additions = {
            child.targets[0].id
            for child in ast.walk(node)
            if isinstance(child, ast.Assign)
            and len(child.targets) == 1
            and isinstance(child.targets[0], ast.Name)
            and isinstance(child.value, ast.BinOp)
            and isinstance(child.value.op, ast.Add)
            and isinstance(child.value.left, ast.Name)
            and isinstance(child.value.right, ast.Name)
            and child.value.left.id in arguments
            and child.value.right.id in arguments
        }
        if any(
            isinstance(child, ast.Return)
            and isinstance(child.value, ast.BinOp)
            and isinstance(child.value.op, ast.Add)
            and isinstance(child.value.left, ast.Name)
            and isinstance(child.value.right, ast.Name)
            and child.value.left.id in arguments
            and child.value.right.id in arguments
            for child in ast.walk(node)
        ) or any(
            isinstance(child, ast.Return)
            and isinstance(child.value, ast.Name)
            and child.value.id in additions
            for child in ast.walk(node)
        ):
            return True
    return False
