from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluator.benchmarks import LANGUAGES, load_benchmarks
from evaluator.checkpoints import list_checkpoints
from evaluator.reports import compare_summaries
from evaluator.scoring import DEFAULT_WEIGHTS, score_case, summarize
from evaluator.storage import latest_result_dirs, save_result_bundle
from evaluator.validators import _detect_languages, _runtime_command, validate_output
from web_app import evaluator_result_payload, evaluator_state_payload


class EvaluatorTests(unittest.TestCase):
    def test_benchmark_has_at_least_fifty_tests_across_all_languages(self) -> None:
        cases = load_benchmarks()
        counts = {language: sum(case["language"] == language for case in cases) for language in LANGUAGES}
        self.assertGreaterEqual(len(cases), 50)
        self.assertEqual(set(counts), set(LANGUAGES))
        self.assertTrue(all(counts.values()), counts)

    def test_benchmark_loader_rejects_duplicate_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            case = {
                "id": "same",
                "language": "Python",
                "request": "test",
                "expected_behavior": "test",
                "validation_type": "syntax_and_structure",
                "difficulty": "easy",
            }
            path.write_text(json.dumps({"tests": [case, case]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "must be unique"):
                load_benchmarks(path)

    def test_python_accepts_different_correct_addition_implementations(self) -> None:
        case = {
            "id": "python_add",
            "language": "Python",
            "request": "Add two numbers",
            "expected_behavior": "Define add and return the sum",
            "validation_type": "syntax_and_behavior",
            "difficulty": "easy",
            "checks": {
                "required_functions": ["add"],
                "behavior": {"type": "static_addition"},
            },
        }
        for code in (
            "def add(a, b):\n    return a + b\n",
            "def add(x, y):\n    result = x + y\n    return result\n",
        ):
            with self.subTest(code=code):
                result = validate_output(case, code)
                self.assertTrue(result["syntax"])
                self.assertTrue(result["task_fulfillment"])
                self.assertTrue(result["behavioral_correctness"])
                self.assertTrue(result["correct"])

    def test_classifies_bad_syntax_wrong_language_and_contamination(self) -> None:
        case = {
            "id": "python_bad",
            "language": "Python",
            "request": "Define add",
            "expected_behavior": "Define a function",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {"required_functions": ["add"]},
        }
        result = validate_output(
            case,
            "function add(a, b) => Debug.LogErrorSettings.Debug.LogErrorSettings",
        )
        self.assertIn("WRONG_LANGUAGE", result["errors"])
        self.assertIn("CONTEXT_CONTAMINATION", result["errors"])
        self.assertIn("INVALID_SYNTAX", result["errors"])

    def test_html_css_and_sql_validate_structurally(self) -> None:
        html_case = {
            "id": "html_heading",
            "language": "HTML",
            "request": "Heading",
            "expected_behavior": "h1 says Hello",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {"required_elements": [{"tag": "h1", "text": "Hello"}]},
        }
        self.assertTrue(validate_output(html_case, "<h1>Hello</h1>")["correct"])
        self.assertIn(
            "INVALID_SYNTAX",
            validate_output(html_case, "<h1>Hello")["errors"],
        )
        css_case = {
            "id": "css_red",
            "language": "CSS",
            "request": "Make paragraph red",
            "expected_behavior": "p selector has red color",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {
                "required_declarations": [
                    {"selector": "p", "property": "color", "value": "red"}
                ]
            },
        }
        self.assertTrue(validate_output(css_case, "p { color: red; }")["correct"])
        sql_case = {
            "id": "sql_table",
            "language": "SQL",
            "request": "Create users table",
            "expected_behavior": "Table with id and username",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {
                "required_tables": ["users"],
                "required_columns": ["id", "username"],
            },
        }
        self.assertTrue(
            validate_output(
                sql_case,
                "CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT);",
            )["correct"]
        )

    def test_sql_validator_does_not_allow_database_attachments(self) -> None:
        case = {
            "id": "sql_attach",
            "language": "SQL",
            "request": "Select data",
            "expected_behavior": "Valid SQL",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {"required_tokens": ["SELECT"]},
        }
        result = validate_output(case, "ATTACH DATABASE '/secret.db' AS secret;")
        self.assertIn("INVALID_SYNTAX", result["errors"])

    def test_scoring_normalizes_weights_for_inapplicable_behavior(self) -> None:
        validation = {
            "syntax": 1.0,
            "task_fulfillment": 1.0,
            "relevance": 1.0,
            "completeness": 1.0,
            "behavioral_correctness": None,
        }
        self.assertEqual(score_case(validation, DEFAULT_WEIGHTS), 100.0)

    def test_storage_keeps_runs_immutable_and_dashboard_reads_latest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            detail = {
                "test_id": "python_001",
                "language": "Python",
                "difficulty": "easy",
                "correct": True,
                "score": 100.0,
                "errors": ["GOOD"],
                "validation": {
                    "syntax": 1.0,
                    "task_fulfillment": 1.0,
                    "relevance": 1.0,
                    "completeness": 1.0,
                    "behavioral_correctness": None,
                },
                "ai_evaluation": None,
            }
            summary = summarize(
                [detail],
                checkpoint="run-1",
                step=10,
                val_loss=0.5,
                weights=DEFAULT_WEIGHTS,
            )
            first = save_result_bundle(
                "run-1", summary, [detail], [], results_root=root
            )
            second = save_result_bundle(
                "run-1", summary, [detail], [], results_root=root
            )
            self.assertNotEqual(first, second)
            self.assertEqual(len(list((root / "run-1").iterdir())), 2)
            self.assertIn("run-1", latest_result_dirs(root))

    def test_checkpoint_scanner_uses_existing_torch_layout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "best.pt").write_bytes(b"legacy")
            (root / "run-1").mkdir()
            (root / "run-1" / "best.pt").write_bytes(b"model")
            self.assertEqual(
                set(list_checkpoints(root)),
                {"default", "run-1"},
            )

    def test_compare_reports_language_regression_and_unchanged(self) -> None:
        summaries = {
            "run-1": {
                "overall_score": 50.0,
                "checkpoint_step": 1,
                "score_by_language": {"Python": 60.0, "PHP": 40.0},
            },
            "run-2": {
                "overall_score": 51.0,
                "checkpoint_step": 2,
                "score_by_language": {"Python": 60.0, "PHP": 33.0},
            },
        }
        changes = compare_summaries(summaries, ["run-1", "run-2"])["changes"]
        self.assertEqual(
            next(item for item in changes if item["language"] == "PHP")["change_points"],
            -7.0,
        )
        self.assertEqual(
            next(item for item in changes if item["language"] == "Python")["status"],
            "unchanged",
        )


class LanguageDetectionTests(unittest.TestCase):
    def test_php_function_is_not_detected_as_javascript(self) -> None:
        source = "<?php\nfunction add($a, $b) { return $a + $b; }\n?>"
        detected = _detect_languages(source)
        self.assertIn("PHP", detected)
        self.assertNotIn("JavaScript", detected)

    def test_javascript_function_is_still_detected(self) -> None:
        source = "function add(a, b) { return a + b; }"
        self.assertIn("JavaScript", _detect_languages(source))

    def test_php_runtime_override_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "php.exe"
            executable.write_bytes(b"")
            with patch.dict("os.environ", {"PHP_BINARY": str(executable)}):
                self.assertEqual(_runtime_command("php"), str(executable))

    @unittest.skipUnless(_runtime_command("php"), "php runtime is unavailable")
    def test_php_syntax_accepts_php_tag(self) -> None:
        case = {
            "id": "php_add",
            "language": "PHP",
            "request": "Create a function that adds two numbers.",
            "expected_behavior": "Define add.",
            "validation_type": "syntax_and_structure",
            "difficulty": "easy",
            "checks": {"required_functions": ["add"]},
        }
        result = validate_output(
            case, "<?php\nfunction add($a, $b) { return $a + $b; }\n?>"
        )
        self.assertTrue(result["syntax_valid"])
        self.assertNotIn("MIXED_LANGUAGE", result["errors"])


if __name__ == "__main__":
    unittest.main()
