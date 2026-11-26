import tempfile
import unittest
from pathlib import Path

import torch

from finetune import get_batch, learning_rate_scale, load_tokens


class FineTuneTests(unittest.TestCase):
    def test_load_tokens_uses_tokenizer_and_checks_sequence_length(self) -> None:
        class ByteTokenizer:
            def __call__(self, text: str, *, add_special_tokens: bool) -> dict[str, list[int]]:
                self.add_special_tokens = add_special_tokens
                return {"input_ids": list(text.encode("utf-8"))}

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "data.txt"
            path.write_text("abcdef", encoding="utf-8")
            tokenizer = ByteTokenizer()
            tokens = load_tokens(path, "training", tokenizer, sequence_length=4)

            self.assertEqual(tokens.tolist(), list(b"abcdef"))
            self.assertFalse(tokenizer.add_special_tokens)
            with self.assertRaisesRegex(ValueError, "more than 6 tokens"):
                load_tokens(path, "training", tokenizer, sequence_length=6)

    def test_get_batch_returns_next_token_targets(self) -> None:
        data = torch.arange(30)
        inputs, targets = get_batch(
            data,
            batch_size=4,
            sequence_length=8,
            device=torch.device("cpu"),
        )

        self.assertEqual(inputs.shape, (4, 8))
        self.assertEqual(targets.shape, (4, 8))
        torch.testing.assert_close(targets, inputs + 1)

    def test_cosine_learning_rate_warms_up_then_decays(self) -> None:
        self.assertAlmostEqual(learning_rate_scale(1, 10, 2), 0.5)
        self.assertAlmostEqual(learning_rate_scale(2, 10, 2), 1.0)
        self.assertGreater(learning_rate_scale(3, 10, 2), learning_rate_scale(8, 10, 2))
        self.assertAlmostEqual(learning_rate_scale(10, 10, 2), 0.0)


if __name__ == "__main__":
    unittest.main()
