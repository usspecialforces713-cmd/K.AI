from __future__ import annotations

import unittest

from generate import encode_prompt


class PromptEncodingTests(unittest.TestCase):
    def test_encodes_utf8_bytes_within_the_context_window(self) -> None:
        self.assertEqual(encode_prompt("é", 2), [195, 169])

    def test_rejects_prompts_larger_than_the_context_window(self) -> None:
        with self.assertRaisesRegex(ValueError, "context window is 1 byte"):
            encode_prompt("é", 1)


if __name__ == "__main__":
    unittest.main()
