from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from build_balanced_corpus import build_corpus
from create_instruction_corpus import CURATED, build_dataset
from evaluator.benchmarks import load_benchmarks
from evaluator.generation import format_prompt


class InstructionCorpusTests(unittest.TestCase):
    def test_builds_all_languages_with_the_dashboard_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            data_root = Path(temporary)
            (data_root / "catalog.json").write_text(
                json.dumps({"version": 1, "datasets": {}}), encoding="utf-8"
            )
            result = build_dataset(data_root, name="instruction-test")

            self.assertEqual(result["examples"], len(CURATED))
            self.assertEqual(
                result["train_examples"] + result["val_examples"], len(CURATED)
            )
            train = (data_root / "instruction-test" / "train.txt").read_text(
                encoding="utf-8"
            )
            val = (data_root / "instruction-test" / "val.txt").read_text(
                encoding="utf-8"
            )
            self.assertIn("Language: Python; Request:", train + val)
            self.assertIn("Language: SQL; Request:", train + val)
            self.assertIn("<!-- Language: HTML; Request:", train + val)
            self.assertIn("/* Language: CSS; Request:", train + val)

            catalog = json.loads(
                (data_root / "catalog.json").read_text(encoding="utf-8")
            )
            self.assertIn("instruction-test", catalog["datasets"])


class BalancedCorpusTests(unittest.TestCase):
    def _write(self, root: Path, name: str, text: str) -> None:
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "train.txt").write_text(text, encoding="utf-8")

    def test_excludes_holdout_deduplicates_and_repeats_instructions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            data_root = Path(temporary)
            self._write(
                data_root,
                "src-a",
                "def alpha(value):\n    total = value + 1\n    return total\n\n"
                "def alpha(value):\n    total = value + 1\n    return total\n\n"
                "def beta(value):\n    total = value * 2\n    return total\n\n"
                "ceci est du texte non ascii: éàüö\n",
            )
            self._write(
                data_root,
                "src-b",
                "<?php\nfunction gamma() {\n    return 3;\n}\n",
            )
            self._write(
                data_root,
                "holdout",
                "def secret_holdout():\n    return 'never trained'\n",
            )
            self._write(
                data_root,
                "instruction",
                "# Language: Python; Request: add two numbers.\n"
                "def add(a, b):\n    return a + b\n\n",
            )
            self._write(
                data_root,
                "instruction-val",
                "# Language: Python; Request: subtract two numbers.\n"
                "def sub(a, b):\n    return a - b\n\n",
            )
            instruction = data_root / "instruction"
            (instruction / "val.txt").write_text(
                (data_root / "instruction-val" / "train.txt").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            (data_root / "catalog.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "datasets": {
                            name: {}
                            for name in (
                                "src-a",
                                "src-b",
                                "holdout",
                                "instruction",
                            )
                        },
                    }
                ),
                encoding="utf-8",
            )

            manifest = build_corpus(
                data_root,
                data_root / "balanced",
                sources=("src-a", "src-b"),
                holdout=("holdout",),
                instruction_name="instruction",
                instruction_repeat=2,
                validation_fraction=0.25,
                min_train_bytes=1,
                min_val_bytes=1,
                seed=1,
            )

            train = (data_root / "balanced" / "train.txt").read_text(
                encoding="utf-8"
            )
            val = (data_root / "balanced" / "val.txt").read_text(
                encoding="utf-8"
            )
            test = (data_root / "balanced" / "test.txt").read_text(
                encoding="utf-8"
            )
            combined = train + val

            self.assertIn("def alpha", combined)
            self.assertIn("function gamma", combined)
            self.assertEqual(combined.count("def alpha"), 1)
            self.assertNotIn("non ascii", combined)
            self.assertNotIn("secret_holdout", combined)
            self.assertIn("secret_holdout", test)
            self.assertEqual(train.count("add two numbers"), 2)
            self.assertEqual(train.count("subtract two numbers"), 0)
            self.assertEqual(val.count("subtract two numbers"), 1)
            self.assertGreater(manifest["train_bytes"], 0)
            self.assertGreater(manifest["test_bytes"], 0)

            catalog = json.loads(
                (data_root / "catalog.json").read_text(encoding="utf-8")
            )
            self.assertIn("balanced", catalog["datasets"])


class HoldoutBenchmarkTests(unittest.TestCase):
    def test_prompts_fit_the_context_and_do_not_reuse_training_requests(self) -> None:
        root = Path(__file__).resolve().parent.parent
        path = root / "benchmarks" / "holdout_v1.json"
        cases = load_benchmarks(path)
        self.assertEqual(len(cases), 18)
        curated_requests = {request for _, request, _ in CURATED}
        for case in cases:
            self.assertLessEqual(len(format_prompt(case).encode("utf-8")), 128)
            self.assertNotIn(case["request"], curated_requests)


if __name__ == "__main__":
    unittest.main()
