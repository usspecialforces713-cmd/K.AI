import tempfile
import unittest
import json
from pathlib import Path
from unittest.mock import patch

from combine_data import combine_datasets
from prepare_data import build_dataset, update_catalog
import web_app


class PrepareDataTests(unittest.TestCase):
    def test_dashboard_lists_legacy_and_named_checkpoints(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "best.pt").write_bytes(b"legacy")
            named = root / "experiment-1"
            named.mkdir()
            (named / "best.pt").write_bytes(b"named")

            with patch.object(web_app, "CHECKPOINT_ROOT", root), patch.object(
                web_app, "pretrained_available", return_value=False
            ):
                self.assertEqual(
                    web_app.list_checkpoints(), ["default", "experiment-1"]
                )
                self.assertEqual(web_app.checkpoint_path("default"), root / "best.pt")
                self.assertEqual(
                    web_app.checkpoint_path("experiment-1"),
                    named / "best.pt",
                )

    def test_dashboard_lists_pretrained_engine_when_available(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            with patch.object(web_app, "CHECKPOINT_ROOT", root), patch.object(
                web_app, "pretrained_available", return_value=True
            ):
                self.assertEqual(web_app.list_checkpoints(), ["qwen-coder"])

    def test_dashboard_reports_saved_datasets_and_actual_file_sizes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            dataset_dir = root / "project"
            dataset_dir.mkdir()
            (dataset_dir / "train.txt").write_bytes(b"training")
            (dataset_dir / "val.txt").write_bytes(b"validation")
            (root / "catalog.json").write_text(
                json.dumps(
                    {
                        "version": 1,
                        "datasets": {
                            "project": {"train_files": 3, "val_files": 1},
                            "missing": {"train_files": 2, "val_files": 1},
                        },
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(web_app, "DATA_ROOT", root):
                state = web_app.load_dataset_state()

            self.assertEqual(state[0]["name"], "missing")
            self.assertFalse(state[0]["available"])
            self.assertEqual(state[1]["train_bytes"], 8)
            self.assertEqual(state[1]["val_bytes"], 10)
            self.assertTrue(state[1]["available"])

    def test_combines_cataloged_splits_without_leaking_validation_into_training(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for name, train, val in (
                ("first", b"first training data" * 10, b"first validation data" * 10),
                ("second", b"second training data" * 10, b"second validation data" * 10),
            ):
                dataset_dir = root / name
                dataset_dir.mkdir()
                (dataset_dir / "train.txt").write_bytes(train)
                (dataset_dir / "val.txt").write_bytes(val)
            (root / "catalog.json").write_text(
                json.dumps({"version": 1, "datasets": {"first": {}, "second": {}}}),
                encoding="utf-8",
            )

            result = combine_datasets(
                root,
                root / "combined",
                datasets=("second", "first"),
                context_size=16,
            )

            combined_train = (root / "combined" / "train.txt").read_bytes()
            combined_val = (root / "combined" / "val.txt").read_bytes()
            self.assertEqual(
                combined_train,
                b"first training data" * 10 + b"\n\n" + b"second training data" * 10,
            )
            self.assertEqual(
                combined_val,
                b"first validation data" * 10
                + b"\n\n"
                + b"second validation data" * 10,
            )
            self.assertEqual(len(result["datasets"]), 2)
            self.assertNotIn(b"validation", combined_train)
            self.assertNotIn(b"training", combined_val)

    def test_combines_entire_held_out_projects_into_separate_test_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            for name, train, val in (
                ("train-project", b"training code " * 20, b"validation code " * 20),
                ("test-project", b"held out train " * 20, b"held out val " * 20),
            ):
                dataset_dir = root / name
                dataset_dir.mkdir()
                (dataset_dir / "train.txt").write_bytes(train)
                (dataset_dir / "val.txt").write_bytes(val)
            (root / "catalog.json").write_text(
                json.dumps(
                    {"version": 1, "datasets": {"train-project": {}, "test-project": {}}}
                ),
                encoding="utf-8",
            )

            result = combine_datasets(
                root,
                root / "combined",
                holdout_datasets=("test-project",),
                context_size=16,
            )

            train_data = (root / "combined" / "train.txt").read_bytes()
            val_data = (root / "combined" / "val.txt").read_bytes()
            test_data = (root / "combined" / "test.txt").read_bytes()
            self.assertIn(b"training code", train_data)
            self.assertIn(b"validation code", val_data)
            self.assertNotIn(b"held out", train_data)
            self.assertNotIn(b"held out", val_data)
            self.assertIn(b"held out train", test_data)
            self.assertIn(b"held out val", test_data)
            self.assertEqual(result["test_bytes"], len(test_data))
            self.assertTrue(
                all(not dataset["held_out"] for dataset in result["datasets"] if dataset["name"] == "train-project")
            )
            self.assertTrue(
                all(dataset["held_out"] for dataset in result["datasets"] if dataset["name"] == "test-project")
            )

    def test_combiner_preserves_all_source_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "project"
            source.mkdir()
            train_bytes = b"def train():\r\n    return 1  \r\n"
            val_bytes = b"def validate():\n\treturn 2\n"
            (source / "train.txt").write_bytes(train_bytes)
            (source / "val.txt").write_bytes(val_bytes)
            (root / "catalog.json").write_text(
                json.dumps({"version": 1, "datasets": {"project": {}}}),
                encoding="utf-8",
            )

            combine_datasets(root, root / "combined", context_size=4)

            combined_train = (root / "combined" / "train.txt").read_bytes()
            combined_val = (root / "combined" / "val.txt").read_bytes()
            self.assertIn(train_bytes, combined_train)
            self.assertIn(val_bytes, combined_val)

    def test_combiner_rejects_catalog_path_traversal_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "catalog.json").write_text(
                json.dumps({"version": 1, "datasets": {"../outside": {}}}),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "invalid dataset name"):
                combine_datasets(root, root / "combined")

    def test_catalog_keeps_other_datasets_and_replaces_same_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_path = Path(temporary_directory) / "catalog.json"
            first_summary = {
                "train_files": 2,
                "val_files": 1,
                "train_bytes": 500,
                "val_bytes": 200,
                "unique_files": 3,
            }
            updated_summary = {
                "train_files": 3,
                "val_files": 1,
                "train_bytes": 900,
                "val_bytes": 300,
                "unique_files": 4,
            }
            update_catalog(
                catalog_path,
                dataset_name="game",
                source_name="my-game",
                summary=first_summary,
                validation_fraction=0.1,
                seed=1337,
            )
            update_catalog(
                catalog_path,
                dataset_name="library",
                source_name="my-library",
                summary=first_summary,
                validation_fraction=0.1,
                seed=1337,
            )
            update_catalog(
                catalog_path,
                dataset_name="game",
                source_name="my-game",
                summary=updated_summary,
                validation_fraction=0.2,
                seed=42,
            )

            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            self.assertEqual(set(catalog["datasets"]), {"game", "library"})
            self.assertEqual(catalog["datasets"]["game"]["train_files"], 3)
            self.assertEqual(catalog["datasets"]["game"]["seed"], 42)
            self.assertEqual(catalog["datasets"]["library"]["train_files"], 2)
            self.assertNotIn(temporary_directory, catalog_path.read_text(encoding="utf-8"))

    def test_collects_selected_non_python_extensions_case_insensitively(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            (source / "one.c").write_text("int one(void) { return 1; }\n" * 8)
            (source / "two.H").write_text("int two(void) { return 2; }\n" * 8)
            (source / "ignored.txt").write_text("not source code\n" * 20)

            summary = build_dataset(
                source,
                root / "train.txt",
                root / "val.txt",
                extensions=(".c", ".h"),
                validation_fraction=0.5,
                min_file_bytes=32,
                context_size=32,
            )

            self.assertEqual(summary["scanned"], 2)
            self.assertEqual(summary["unique_files"], 2)

    def test_defaults_to_syntax_valid_python_and_skips_other_languages(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            (source / "one.py").write_text(
                "def one():\n    return 1\n" * 8, encoding="utf-8"
            )
            (source / "two.py").write_text(
                "def two():\n    return 2\n" * 8, encoding="utf-8"
            )
            (source / "broken.py").write_text(
                "def broken(:\n    return 3\n" * 8, encoding="utf-8"
            )
            (source / "other.js").write_text(
                "function other() { return 4; }\n" * 8, encoding="utf-8"
            )

            summary = build_dataset(
                source,
                root / "train.txt",
                root / "val.txt",
                validation_fraction=0.5,
                min_file_bytes=32,
                context_size=32,
            )

            self.assertEqual(summary["scanned"], 3)
            self.assertEqual(summary["invalid_python"], 1)
            self.assertEqual(summary["unique_files"], 2)
            self.assertNotIn(b"function other", (root / "train.txt").read_bytes())
            self.assertNotIn(b"function other", (root / "val.txt").read_bytes())

    def test_preserves_every_byte_of_included_python_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            first = b"# first file\r\nvalue = 1  \r\n"
            second = b"# second file\nvalue = 2\t\n"
            (source / "one.py").write_bytes(first)
            (source / "two.py").write_bytes(second)

            build_dataset(
                source,
                root / "train.txt",
                root / "val.txt",
                validation_fraction=0.5,
                min_file_bytes=1,
                context_size=1,
            )

            outputs = (
                (root / "train.txt").read_bytes(),
                (root / "val.txt").read_bytes(),
            )
            self.assertTrue(any(first in output for output in outputs))
            self.assertTrue(any(second in output for output in outputs))

    def test_builds_deterministic_non_overlapping_splits_and_skips_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            code = "def value():\n    return 123456789\n" * 6
            (source / "one.py").write_text(code, encoding="utf-8")
            (source / "two.py").write_text(
                "def other():\n    return 'a different example'\n" * 6,
                encoding="utf-8",
            )
            (source / "duplicate.py").write_text(code, encoding="utf-8")
            ignored = source / ".venv"
            ignored.mkdir()
            (ignored / "third.py").write_text(code * 3, encoding="utf-8")

            train_path = root / "out" / "train.txt"
            val_path = root / "out" / "val.txt"
            summary = build_dataset(
                source,
                train_path,
                val_path,
                validation_fraction=0.5,
                min_file_bytes=32,
                context_size=32,
                seed=10,
            )
            first_train = train_path.read_bytes()
            first_val = val_path.read_bytes()
            second_summary = build_dataset(
                source,
                train_path,
                val_path,
                validation_fraction=0.5,
                min_file_bytes=32,
                context_size=32,
                seed=10,
            )

            self.assertEqual(summary["duplicates"], 1)
            self.assertEqual(summary["unique_files"], 2)
            self.assertEqual(summary["train_files"], 1)
            self.assertEqual(summary["val_files"], 1)
            self.assertEqual(first_train, train_path.read_bytes())
            self.assertEqual(first_val, val_path.read_bytes())
            self.assertEqual(summary, second_summary)
            self.assertNotEqual(first_train, first_val)

    def test_skips_generated_and_too_large_source_files(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            (source / "good.py").write_text("def ok():\n    return 1\n" * 20, encoding="utf-8")
            (source / "good2.py").write_text("def other():\n    return 2\n" * 20, encoding="utf-8")
            (source / "other.min.js").write_text("(function(){return 1;})()\n" * 10, encoding="utf-8")
            (source / "big.py").write_text(
                "x = '" + ("a" * 5000) + "'\n", encoding="utf-8"
            )

            summary = build_dataset(
                source,
                root / "train.txt",
                root / "val.txt",
                extensions=(".py", ".js"),
                min_file_bytes=32,
                max_file_bytes=1024,
                context_size=32,
                validation_fraction=0.5,
            )

            self.assertEqual(summary["generated"], 1)
            self.assertEqual(summary["too_large"], 1)
            self.assertEqual(summary["unique_files"], 2)

    def test_requires_multiple_valid_files_for_separate_splits(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            (source / "only.py").write_text("x = 1\n" * 30, encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "at least two unique source files"):
                build_dataset(
                    source,
                    root / "train.txt",
                    root / "val.txt",
                    min_file_bytes=32,
                    context_size=32,
                )

    def test_rejects_splits_that_are_too_small_for_context(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            source.mkdir()
            (source / "one.py").write_text("x = 1\n" * 10, encoding="utf-8")
            (source / "two.py").write_text("y = 2\n" * 10, encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "more than 100 bytes"):
                build_dataset(
                    source,
                    root / "train.txt",
                    root / "val.txt",
                    validation_fraction=0.5,
                    min_file_bytes=32,
                    context_size=100,
                )


if __name__ == "__main__":
    unittest.main()
