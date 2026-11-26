from __future__ import annotations

import unittest

from web_app import build_generation_prompt


class GenerationPromptTests(unittest.TestCase):
    def test_formats_task_as_a_language_specific_comment(self) -> None:
        expected = {
            "Python": "# Language: Python; Request: Add two numbers\n",
            "JavaScript": "// Language: JavaScript; Request: Add two numbers\n",
            "PHP": "// Language: PHP; Request: Add two numbers\n",
            "HTML": "<!-- Language: HTML; Request: Add two numbers -->\n",
            "CSS": "/* Language: CSS; Request: Add two numbers */\n",
            "SQL": "-- Language: SQL; Request: Add two numbers\n",
        }

        for language, instruction in expected.items():
            with self.subTest(language=language):
                self.assertEqual(
                    build_generation_prompt(language, "Add two numbers", ""),
                    instruction,
                )

    def test_collapses_multiline_task_and_appends_code_prefix(self) -> None:
        prompt = build_generation_prompt(
            "Python",
            "Add two numbers\nand return the result",
            "def add(a, b):\n",
        )

        self.assertEqual(
            prompt,
            "# Language: Python; Request: Add two numbers and return the result\n"
            "def add(a, b):\n",
        )

    def test_rejects_unsupported_language_and_empty_task(self) -> None:
        with self.assertRaisesRegex(ValueError, "supported programming language"):
            build_generation_prompt("Rust", "Add two numbers", "")
        with self.assertRaisesRegex(ValueError, "1-500 characters"):
            build_generation_prompt("Python", "  \n ", "")

    def test_rejects_oversized_task_or_prefix(self) -> None:
        with self.assertRaisesRegex(ValueError, "1-500 characters"):
            build_generation_prompt("Python", "a" * 501, "")
        with self.assertRaisesRegex(ValueError, "3500 characters or fewer"):
            build_generation_prompt("Python", "Add two numbers", "a" * 3501)


if __name__ == "__main__":
    unittest.main()
