"""Serve a local dashboard for datasets, training, and model completions."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from combine_data import combine_datasets
from create_instruction_dataset import build_dataset
from evaluator.reports import compare_summaries, load_latest_summaries
from evaluator.storage import latest_result_dirs, read_json
from pretrained_engine import DEFAULT_MODEL_ID

ROOT = Path(__file__).resolve().parent
DATA_ROOT = ROOT / "data"
CHECKPOINT_ROOT = ROOT / "checkpoints"
MAX_REQUEST_BYTES = 1_000_000
MAX_LOG_CHARACTERS = 30_000
RUN_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,47}$")
DATASET_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$")
PRETRAINED_CHECKPOINT = "qwen-coder"
GENERATION_LANGUAGES = {
    "Python": "#",
    "JavaScript": "//",
    "PHP": "//",
    "HTML": "<!--",
    "CSS": "/*",
    "SQL": "--",
}

task_lock = threading.Lock()
task_state: dict[str, Any] = {
    "kind": None,
    "label": None,
    "running": False,
    "return_code": None,
    "log": "",
}
task_process: subprocess.Popen[str] | None = None


def load_dataset_state() -> list[dict[str, Any]]:
    catalog_path = DATA_ROOT / "catalog.json"
    if not catalog_path.is_file():
        return []
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    datasets = catalog.get("datasets")
    if not isinstance(datasets, dict):
        raise ValueError(f"invalid dataset catalog format: {catalog_path}")

    results = []
    for name, metadata in sorted(datasets.items()):
        if (
            name in {".", ".."}
            or Path(name).name != name
            or any(character in name for character in '<>:"/\\|?*')
        ):
            raise ValueError(f"invalid dataset name in catalog: {name!r}")
        if not isinstance(metadata, dict):
            raise ValueError(f"invalid catalog entry for dataset: {name}")
        folder = DATA_ROOT / name
        train_path = folder / "train.txt"
        val_path = folder / "val.txt"
        train_bytes = train_path.stat().st_size if train_path.is_file() else None
        val_bytes = val_path.stat().st_size if val_path.is_file() else None
        results.append(
            {
                "name": name,
                "train_bytes": train_bytes,
                "val_bytes": val_bytes,
                "train_files": metadata.get("train_files"),
                "val_files": metadata.get("val_files"),
                "available": train_bytes is not None and val_bytes is not None,
            }
        )
    return results


def pretrained_available() -> bool:
    return (
        importlib.util.find_spec("transformers") is not None
        and importlib.util.find_spec("torch") is not None
    )


def list_checkpoints() -> list[str]:
    checkpoints = []
    if CHECKPOINT_ROOT.is_dir():
        checkpoints = [
            folder.name
            for folder in CHECKPOINT_ROOT.iterdir()
            if folder.is_dir()
            and RUN_NAME_PATTERN.fullmatch(folder.name)
            and (folder / "best.pt").is_file()
        ]
        if (CHECKPOINT_ROOT / "best.pt").is_file():
            checkpoints.append("default")
    if pretrained_available():
        checkpoints.append(PRETRAINED_CHECKPOINT)
    return sorted(checkpoints)


def list_training_corpora() -> list[dict[str, Any]]:
    """Return local train/validation corpus folders that are safe to select."""
    corpora: list[dict[str, Any]] = []
    if not DATA_ROOT.is_dir():
        return corpora
    for folder in sorted(DATA_ROOT.iterdir(), key=lambda item: item.name.casefold()):
        if not folder.is_dir() or not DATASET_NAME_PATTERN.fullmatch(folder.name):
            continue
        train_path = folder / "train.txt"
        val_path = folder / "val.txt"
        if train_path.is_file() and val_path.is_file():
            corpora.append(
                {
                    "name": folder.name,
                    "train_bytes": train_path.stat().st_size,
                    "val_bytes": val_path.stat().st_size,
                    "has_test": (folder / "test.txt").is_file(),
                }
            )
    return corpora


def checkpoint_path(run_name: str) -> Path:
    if run_name == "default":
        return CHECKPOINT_ROOT / "best.pt"
    if not RUN_NAME_PATTERN.fullmatch(run_name):
        raise ValueError("Choose a valid checkpoint")
    return CHECKPOINT_ROOT / run_name / "best.pt"


def build_generation_prompt(language: str, task: str, code_prefix: str) -> str:
    comment = GENERATION_LANGUAGES.get(language)
    if comment is None:
        raise ValueError("Choose a supported programming language")
    single_line_task = " ".join(task.split())
    if not single_line_task or len(single_line_task) > 500:
        raise ValueError("Describe the coding task in 1-500 characters")
    if len(code_prefix) > 3500:
        raise ValueError("Code prefix must be 3500 characters or fewer")

    if language == "HTML":
        instruction = f"<!-- Language: {language}; Request: {single_line_task} -->\n"
    elif language == "CSS":
        instruction = f"/* Language: {language}; Request: {single_line_task} */\n"
    else:
        instruction = f"{comment} Language: {language}; Request: {single_line_task}\n"
    return instruction + code_prefix


def evaluator_state_payload() -> dict[str, Any]:
    run_dirs = latest_result_dirs()
    summaries = load_latest_summaries()
    runs = sorted(
        summaries.values(),
        key=lambda item: (item.get("checkpoint_step", 0), item["checkpoint"]),
    )
    latest_name = max(
        run_dirs,
        key=lambda name: run_dirs[name].name,
        default=None,
    )
    best = max(runs, key=lambda item: item["overall_score"], default=None)
    return {
        "checkpoints_evaluated": len(runs),
        "total_tests": runs[0]["total_tests"] if runs else 0,
        "best_checkpoint": best["checkpoint"] if best else None,
        "latest_checkpoint": latest_name,
        "runs": runs,
        "changes": (
            compare_summaries(
                {item["checkpoint"]: item for item in runs},
                [item["checkpoint"] for item in runs],
            )["changes"]
            if len(runs) > 1
            else []
        ),
    }


def evaluator_result_payload(checkpoint: str) -> dict[str, Any]:
    run_dir = latest_result_dirs().get(checkpoint)
    if run_dir is None:
        raise FileNotFoundError(f"Evaluation results not found for checkpoint: {checkpoint}")
    return {
        "summary": read_json(run_dir / "summary.json"),
        "details": read_json(run_dir / "detailed_results.json"),
        "outputs": read_json(run_dir / "generated_outputs.json"),
    }


def get_task_snapshot() -> dict[str, Any]:
    with task_lock:
        if task_process is not None and task_process.poll() is not None:
            task_state["running"] = False
            task_state["return_code"] = task_process.returncode
        return dict(task_state)


def append_task_log(text: str) -> None:
    with task_lock:
        task_state["log"] = (task_state["log"] + text)[-MAX_LOG_CHARACTERS:]


def run_task(command: list[str], *, kind: str, label: str) -> None:
    global task_process
    with task_lock:
        if task_process is not None and task_process.poll() is None:
            raise RuntimeError("Another preparation or training task is already running")
        process = subprocess.Popen(
            command,
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        task_process = process
        task_state.update(
            kind=kind,
            label=label,
            running=True,
            return_code=None,
            log="",
        )

    def read_output() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            append_task_log(line)
        return_code = process.wait()
        with task_lock:
            if task_process is process:
                task_state["running"] = False
                task_state["return_code"] = return_code
                status = "finished successfully" if return_code == 0 else "failed"
                task_state["log"] += f"\nTask {status} (exit code {return_code}).\n"
                task_state["log"] = task_state["log"][-MAX_LOG_CHARACTERS:]

    threading.Thread(target=read_output, daemon=True).start()


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "LocalCodingDashboard/1.0"

    def log_message(self, format: str, *args: object) -> None:
        print(f"[dashboard] {self.address_string()} - {format % args}")

    def _send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length < 1 or content_length > MAX_REQUEST_BYTES:
            raise ValueError("Request body is empty or too large")
        payload = json.loads(self.rfile.read(content_length))
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    def _require_local_origin(self) -> None:
        host = self.headers.get("Host", "").split(":", 1)[0].lower()
        if host not in {"127.0.0.1", "localhost"}:
            raise PermissionError("Dashboard only accepts requests from localhost")
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        }:
            raise PermissionError("Cross-origin requests are not accepted")

    def do_GET(self) -> None:
        if self.path == "/":
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/evaluator":
            body = (ROOT / "evaluator" / "dashboard" / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/evaluator/state":
            try:
                self._send_json(evaluator_state_payload())
            except (OSError, ValueError, json.JSONDecodeError) as error:
                self._send_json({"error": str(error)}, status=500)
            return
        if self.path.startswith("/api/evaluator/results?"):
            query = parse_qs(urlparse(self.path).query)
            checkpoint_names = query.get("checkpoint", [])
            if len(checkpoint_names) != 1 or not RUN_NAME_PATTERN.fullmatch(checkpoint_names[0]):
                self._send_json({"error": "Choose a valid checkpoint"}, status=400)
                return
            try:
                self._send_json(evaluator_result_payload(checkpoint_names[0]))
            except FileNotFoundError as error:
                self._send_json({"error": str(error)}, status=404)
            except (OSError, json.JSONDecodeError, ValueError) as error:
                self._send_json({"error": str(error)}, status=500)
            return
        if self.path == "/api/state":
            try:
                self._send_json(
                    {
                        "datasets": load_dataset_state(),
                        "checkpoints": list_checkpoints(),
                        "corpora": list_training_corpora(),
                        "task": get_task_snapshot(),
                        "combined_exists": (
                            (DATA_ROOT / "combined" / "train.txt").is_file()
                            and (DATA_ROOT / "combined" / "val.txt").is_file()
                        ),
                    }
                )
            except (OSError, json.JSONDecodeError, ValueError) as error:
                self._send_json({"error": str(error)}, status=500)
            return
        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        try:
            self._require_local_origin()
            payload = self._read_json()
            if self.path == "/api/prepare":
                self._prepare_dataset(payload)
            elif self.path == "/api/create-instruction-dataset":
                self._create_instruction_dataset(payload)
            elif self.path == "/api/combine":
                if get_task_snapshot()["running"]:
                    raise RuntimeError(
                        "Wait for the current preparation or training task to finish"
                    )
                self._combine_datasets(payload)
            elif self.path == "/api/train":
                self._start_training(payload)
            elif self.path == "/api/generate":
                self._generate_completion(payload)
            elif self.path == "/api/evaluate":
                self._evaluate_checkpoint(payload)
            else:
                self._send_json({"error": "Not found"}, status=404)
        except (ValueError, PermissionError, FileNotFoundError) as error:
            self._send_json({"error": str(error)}, status=400)
        except (OSError, RuntimeError, json.JSONDecodeError) as error:
            self._send_json({"error": str(error)}, status=500)

    def _prepare_dataset(self, payload: dict[str, Any]) -> None:
        source_value = payload.get("source")
        dataset_name = payload.get("name")
        if not isinstance(source_value, str) or not source_value.strip():
            raise ValueError("Enter a source folder path")
        if (
            not isinstance(dataset_name, str)
            or not DATASET_NAME_PATTERN.fullmatch(dataset_name)
        ):
            raise ValueError("Dataset name must start with a letter or number")
        source = Path(source_value).expanduser().resolve()
        if not source.is_dir():
            raise FileNotFoundError(f"Source folder does not exist: {source}")

        command = [
            sys.executable,
            "-u",
            str(ROOT / "prepare_data.py"),
            "--source",
            str(source),
            "--dataset-name",
            dataset_name,
        ]
        run_task(command, kind="prepare", label=f"Preparing {dataset_name}")
        self._send_json({"ok": True, "message": f"Preparing dataset {dataset_name}"})

    def _create_instruction_dataset(self, payload: dict[str, Any]) -> None:
        name = payload.get("name", "instruction-code-v1")
        if not isinstance(name, str) or not DATASET_NAME_PATTERN.fullmatch(name):
            raise ValueError("Dataset name must start with a letter or number")
        result = build_dataset(DATA_ROOT, name=name)
        self._send_json(
            {
                "ok": True,
                "message": (
                    f"Created {name} with {result['train_examples']} training examples "
                    f"and {result['val_examples']} validation examples"
                ),
            }
        )

    def _combine_datasets(self, payload: dict[str, Any]) -> None:
        selected = payload.get("datasets")
        if not isinstance(selected, list) or not selected:
            raise ValueError("Select at least one training project")
        if not all(isinstance(name, str) for name in selected):
            raise ValueError("Dataset selections must be names")
        holdout = payload.get("holdout_datasets", [])
        if not isinstance(holdout, list) or not all(
            isinstance(name, str) for name in holdout
        ):
            raise ValueError("Held-out dataset selections must be names")
        result = combine_datasets(
            DATA_ROOT,
            DATA_ROOT / "combined",
            datasets=tuple(selected),
            holdout_datasets=tuple(holdout),
        )
        message = (
            f"Combined {len(selected)} training projects into data/combined"
        )
        if "test_path" in result:
            message += (
                f" and reserved {len(holdout)} project(s) for data/combined/test.txt"
            )
        self._send_json(
            {
                "ok": True,
                "message": message,
            }
        )

    def _start_training(self, payload: dict[str, Any]) -> None:
        run_name = payload.get("name")
        steps = payload.get("steps")
        corpus_name = payload.get("corpus", "combined")
        if not isinstance(run_name, str) or not RUN_NAME_PATTERN.fullmatch(run_name):
            raise ValueError(
                "Run name must be 1-48 letters, numbers, underscores, or hyphens"
            )
        if run_name == "default":
            raise ValueError("'default' is reserved for the existing root checkpoint")
        if not isinstance(steps, int) or isinstance(steps, bool) or not 1 <= steps <= 100_000:
            raise ValueError("Training steps must be an integer from 1 to 100000")
        if run_name in list_checkpoints():
            raise ValueError(f"Checkpoint already exists for run {run_name!r}")
        available_corpora = {corpus["name"] for corpus in list_training_corpora()}
        if not isinstance(corpus_name, str) or corpus_name not in available_corpora:
            raise ValueError("Choose an available training corpus")
        train_file = DATA_ROOT / corpus_name / "train.txt"
        val_file = DATA_ROOT / corpus_name / "val.txt"
        if not train_file.is_file() or not val_file.is_file():
            raise FileNotFoundError("Selected corpus is missing train.txt or val.txt")

        command = [
            sys.executable,
            "-u",
            str(ROOT / "train.py"),
            "--train-file",
            str(train_file),
            "--val-file",
            str(val_file),
            "--output",
            str(CHECKPOINT_ROOT / run_name),
            "--steps",
            str(steps),
            "--eval-interval",
            str(min(100, steps)),
        ]
        run_task(
            command,
            kind="train",
            label=f"Training {run_name} from {corpus_name} ({steps} steps)",
        )
        self._send_json({"ok": True, "message": f"Training run {run_name} started"})

    def _generate_completion(self, payload: dict[str, Any]) -> None:
        run_name = payload.get("checkpoint")
        language = payload.get("language")
        task = payload.get("task")
        code_prefix = payload.get("prompt", "")
        max_new_tokens = payload.get("max_new_tokens", 200)
        if not isinstance(run_name, str) or not RUN_NAME_PATTERN.fullmatch(run_name):
            raise ValueError("Choose a valid checkpoint")
        if not isinstance(language, str):
            raise ValueError("Choose a supported programming language")
        if not isinstance(task, str):
            raise ValueError("Describe the coding task")
        if not isinstance(code_prefix, str):
            raise ValueError("Code prefix must be text")
        if (
            not isinstance(max_new_tokens, int)
            or isinstance(max_new_tokens, bool)
            or not 1 <= max_new_tokens <= 512
        ):
            raise ValueError("Maximum generated tokens must be from 1 to 512")

        if run_name == PRETRAINED_CHECKPOINT:
            if not pretrained_available():
                raise RuntimeError(
                    "The pretrained engine is not installed. Run "
                    "python -m pip install -r requirements-finetune.txt"
                )
            build_generation_prompt(language, task, code_prefix)
            command = [
                sys.executable,
                "-u",
                str(ROOT / "generate_pretrained.py"),
                "--model-id",
                DEFAULT_MODEL_ID,
                "--language",
                language,
                "--task",
                task,
                "--prompt",
                code_prefix,
                "--max-new-tokens",
                str(max_new_tokens),
            ]
            timeout = 600
        else:
            checkpoint = checkpoint_path(run_name)
            if not checkpoint.is_file():
                raise FileNotFoundError(f"Checkpoint not found: {run_name}")
            prompt = build_generation_prompt(language, task, code_prefix)
            command = [
                sys.executable,
                "-u",
                str(ROOT / "generate.py"),
                "--checkpoint",
                str(checkpoint),
                "--prompt",
                prompt,
                "--max-new-tokens",
                str(max_new_tokens),
            ]
            timeout = 180

        try:
            result = subprocess.run(
                command,
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(
                f"Generation exceeded the {timeout}-second time limit"
            ) from error
        if result.returncode != 0:
            details = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"Generation failed: {details}")
        self._send_json({"ok": True, "completion": result.stdout})

    def _evaluate_checkpoint(self, payload: dict[str, Any]) -> None:
        run_name = payload.get("checkpoint")
        if not isinstance(run_name, str) or not RUN_NAME_PATTERN.fullmatch(run_name):
            raise ValueError("Choose a valid checkpoint")

        command = [
            sys.executable,
            "-u",
            "-m",
            "evaluator",
            "run",
            "--checkpoint",
            run_name,
        ]
        if run_name == PRETRAINED_CHECKPOINT:
            if not pretrained_available():
                raise RuntimeError(
                    "The pretrained engine is not installed. Run "
                    "python -m pip install -r requirements-finetune.txt"
                )
            command.extend(["--engine", "pretrained", "--model-id", DEFAULT_MODEL_ID])
        else:
            checkpoint = checkpoint_path(run_name)
            if not checkpoint.is_file():
                raise FileNotFoundError(f"Checkpoint not found: {run_name}")
        run_task(command, kind="evaluate", label=f"Evaluating {run_name}")
        self._send_json({"ok": True, "message": f"Evaluation for {run_name} started"})


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), DashboardHandler)
    print("Local coding dashboard: http://127.0.0.1:8000")
    print("Only this computer can connect. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping local dashboard.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
