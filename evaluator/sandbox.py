from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

WRAPPER = r"""
import contextlib, io, json, sys
payload = json.load(sys.stdin)
namespace = {"__name__": "__codeforge_candidate__"}
try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        exec(compile(payload["code"], "<generated>", "exec"), namespace, namespace)
        function = namespace[payload["function"]]
        results = []
        for case in payload["cases"]:
            value = function(*case.get("args", []), **case.get("kwargs", {}))
            results.append(value == case["expected"])
    json.dump({"passed": all(results), "cases": results}, sys.stdout)
except BaseException as error:
    json.dump({"passed": False, "runtime_error": type(error).__name__ + ": " + str(error)}, sys.stdout)
"""


def run_python_behavior(
    code: str,
    behavior: dict[str, Any],
    *,
    image: str,
    timeout_seconds: int,
    memory: str,
    cpus: str,
    pids_limit: int,
) -> dict[str, Any]:
    docker = shutil.which("docker")
    if docker is None:
        raise RuntimeError(
            "Behavioral execution requires Docker; install/start Docker or run without --sandbox-behavior"
        )
    function = behavior.get("function")
    cases = behavior.get("cases")
    if (
        not isinstance(function, str)
        or not function.isidentifier()
        or not isinstance(cases, list)
        or not cases
        or len(cases) > 20
    ):
        raise ValueError("invalid Python behavior test definition")
    payload = json.dumps(
        {"code": code, "function": function, "cases": cases},
        ensure_ascii=True,
    )
    command = [
        docker,
        "run",
        "--rm",
        "--pull=never",
        "--network=none",
        "--memory",
        memory,
        "--cpus",
        cpus,
        "--pids-limit",
        str(pids_limit),
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=16m",
        "--user",
        "65534:65534",
        "--cap-drop=ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--entrypoint",
        "python",
        image,
        "-I",
        "-S",
        "-c",
        WRAPPER,
    ]
    try:
        result = subprocess.run(
            command,
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
            env={"PATH": ""},
        )
    except subprocess.TimeoutExpired:
        return {"passed": False, "runtime_error": "sandbox timeout"}
    if result.returncode != 0:
        return {
            "passed": False,
            "runtime_error": (result.stderr or f"Docker exited {result.returncode}")[:500],
        }
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"passed": False, "runtime_error": "sandbox returned invalid output"}
    if not isinstance(data, dict) or not isinstance(data.get("passed"), bool):
        return {"passed": False, "runtime_error": "sandbox returned invalid result shape"}
    return data
