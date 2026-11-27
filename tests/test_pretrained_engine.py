import unittest

from evaluator.cli import build_parser, main
from pretrained_engine import build_messages, clean_completion


class CleanCompletionTests(unittest.TestCase):
    def test_strips_wrapping_fence(self):
        text = "```python\ndef add(a, b):\n    return a + b\n```"
        self.assertEqual(clean_completion(text), "def add(a, b):\n    return a + b")

    def test_strips_fence_without_language(self):
        text = "```\nprint('hi')\n```"
        self.assertEqual(clean_completion(text), "print('hi')")

    def test_keeps_inner_fences(self):
        text = "```markdown\n```python\nprint(1)\n```\n```"
        self.assertIn("```python", clean_completion(text))

    def test_drops_prose_after_fence(self):
        text = "```php\n<?php echo 1; ?>\n```\nThis echoes one."
        self.assertEqual(clean_completion(text), "<?php echo 1; ?>")

    def test_handles_unterminated_fence(self):
        text = "```php\n<?php echo 1;"
        self.assertEqual(clean_completion(text), "<?php echo 1;")

    def test_removes_chat_tokens(self):
        text = "print(1)<|im_end|>"
        self.assertEqual(clean_completion(text), "print(1)")

    def test_leaves_plain_code_alone(self):
        text = "const add = (a, b) => a + b;"
        self.assertEqual(clean_completion(text), text)


class BuildMessagesTests(unittest.TestCase):
    def test_includes_language_and_task(self):
        messages = build_messages("Python", "Add two numbers.")
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")
        self.assertIn("Language: Python", messages[1]["content"])
        self.assertIn("Add two numbers.", messages[1]["content"])

    def test_includes_required_names(self):
        messages = build_messages(
            "Python", "Add two numbers.", required_names=["add", "sum_two"]
        )
        self.assertIn("`add`", messages[1]["content"])
        self.assertIn("`sum_two`", messages[1]["content"])

    def test_includes_prefix(self):
        messages = build_messages(
            "Python", "Finish this.", code_prefix="def add(a, b):"
        )
        self.assertIn("def add(a, b):", messages[1]["content"])


class CliTests(unittest.TestCase):
    def test_run_accepts_pretrained_engine(self):
        args = build_parser().parse_args(
            ["run", "--checkpoint", "qwen-coder", "--engine", "pretrained"]
        )
        self.assertEqual(args.engine, "pretrained")
        self.assertEqual(args.checkpoint, "qwen-coder")

    def test_all_is_rejected_for_pretrained_engine(self):
        with self.assertRaisesRegex(ValueError, "only applies to scratch"):
            main(["run", "--all", "--engine", "pretrained"])


if __name__ == "__main__":
    unittest.main()
