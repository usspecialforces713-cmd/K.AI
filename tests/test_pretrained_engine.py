import unittest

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


if __name__ == "__main__":
    unittest.main()
