from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ("ia.ipynb", "kaggle_qwen_coder.ipynb")


class NotebookTests(unittest.TestCase):
    def test_notebooks_are_valid_json(self) -> None:
        for name in NOTEBOOKS:
            path = ROOT / name
            with self.subTest(notebook=name):
                self.assertTrue(path.is_file(), f"missing {name}")
                notebook = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(notebook["nbformat"], 4)
                self.assertTrue(notebook["cells"])

    def test_code_cells_parse_as_python(self) -> None:
        for name in NOTEBOOKS:
            notebook = json.loads((ROOT / name).read_text(encoding="utf-8"))
            for index, cell in enumerate(notebook["cells"]):
                if cell["cell_type"] != "code":
                    continue
                source = "".join(cell["source"])
                with self.subTest(notebook=name, cell=index):
                    ast.parse(source)

    def test_notebooks_do_not_mount_drive_on_kaggle(self) -> None:
        notebook = json.loads((ROOT / "ia.ipynb").read_text(encoding="utf-8"))
        source = "\n".join("".join(cell["source"]) for cell in notebook["cells"])
        self.assertIn("IN_KAGGLE", source)
        self.assertIn("/kaggle/input", source)
        self.assertIn("/kaggle/working", source)
        self.assertEqual(source.count("drive.mount"), 1)

    def test_notebooks_start_without_saved_outputs(self) -> None:
        for name in NOTEBOOKS:
            notebook = json.loads((ROOT / name).read_text(encoding="utf-8"))
            for index, cell in enumerate(notebook["cells"]):
                if cell["cell_type"] != "code":
                    continue
                with self.subTest(notebook=name, cell=index):
                    self.assertEqual(cell["outputs"], [])
                    self.assertIsNone(cell["execution_count"])


if __name__ == "__main__":
    unittest.main()
