from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from create_instruction_dataset import build_dataset


class InstructionDatasetTests(unittest.TestCase):
    def test_creates_prompt_completion_splits_and_catalog_entry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "data"
            result = build_dataset(root)
            train = (root / "instruction-code-v1" / "train.txt").read_text(encoding="utf-8")
            validation = (root / "instruction-code-v1" / "val.txt").read_text(encoding="utf-8")
            catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))

        self.assertEqual(result["examples"], 15)
        self.assertIn("Language:", train)
        self.assertIn("Language:", validation)
        self.assertIn("instruction-code-v1", catalog["datasets"])
        self.assertNotEqual(train, validation)


if __name__ == "__main__":
    unittest.main()
