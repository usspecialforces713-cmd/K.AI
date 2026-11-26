from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

REQUIRED_ENV = ("CODEFORGE_JUDGE_BASE_URL", "CODEFORGE_JUDGE_MODEL", "CODEFORGE_JUDGE_API_KEY")


def judge_available() -> bool:
    return all(os.environ.get(name) for name in REQUIRED_ENV)


def evaluate_with_ai(
    *,
    language: str,
    request: str,
    generated_code: str,
    expected_behavior: str,
) -> dict[str, Any]:
    missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
    if missing:
        raise ValueError("AI judge configuration is missing: " + ", ".join(missing))

    base_url = os.environ["CODEFORGE_JUDGE_BASE_URL"].rstrip("/")
    if not base_url.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise ValueError("AI judge URL must use HTTPS or point to localhost")
    payload = {
        "model": os.environ["CODEFORGE_JUDGE_MODEL"],
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "Evaluate only whether the code meets the request and expected "
                    "behavior. Do not execute it. Return one JSON object with "
                    "boolean correct, numeric score from 0 to 1, a short reason, "
                    "and an errors array using CodeForge error categories."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "language": language,
                        "request": request,
                        "generated_code": generated_code,
                        "expected_behavior": expected_behavior,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
    }
    request_obj = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {os.environ['CODEFORGE_JUDGE_API_KEY']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request_obj, timeout=30) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as error:
        raise RuntimeError(f"AI judge request failed: {error}") from error
    try:
        content = response_payload["choices"][0]["message"]["content"]
        result = json.loads(content)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("AI judge returned an invalid JSON response") from error
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("correct"), bool)
        or not isinstance(result.get("score"), (int, float))
        or isinstance(result.get("score"), bool)
        or not 0 <= result["score"] <= 1
        or not isinstance(result.get("reason"), str)
        or not isinstance(result.get("errors"), list)
        or not all(isinstance(error, str) for error in result["errors"])
    ):
        raise ValueError("AI judge response must contain correct, score, reason, errors")
    return {
        "correct": result["correct"],
        "score": float(result["score"]),
        "reason": result["reason"],
        "errors": result["errors"],
    }
