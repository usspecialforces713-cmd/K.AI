import unittest
import tempfile
from pathlib import Path

import torch

from model import GPTLanguageModel
from train import get_batch, load_bytes


class GPTLanguageModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.model = GPTLanguageModel(
            context_size=16,
            embedding_size=16,
            num_heads=4,
            num_layers=2,
            dropout=0.0,
        )
        self.model.eval()

    def test_forward_returns_logits_for_each_input_byte(self) -> None:
        token_ids = torch.randint(0, 256, (2, 8))
        logits = self.model(token_ids)
        self.assertEqual(logits.shape, (2, 8, 256))

    def test_initial_loss_is_near_uniform_byte_baseline(self) -> None:
        token_ids = torch.randint(0, 256, (2, 8))
        logits = self.model(token_ids)
        targets = torch.randint(0, 256, (2, 8))
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, logits.size(-1)), targets.reshape(-1)
        )
        self.assertLess(loss.item(), 7.0)

    def test_future_tokens_do_not_change_prior_logits(self) -> None:
        first = torch.tensor([[10, 20, 30, 40]])
        changed_future = torch.tensor([[10, 20, 99, 88]])
        first_logits = self.model(first)
        changed_logits = self.model(changed_future)
        torch.testing.assert_close(first_logits[:, :2], changed_logits[:, :2])

    def test_rejects_sequences_longer_than_context(self) -> None:
        with self.assertRaisesRegex(ValueError, "exceeds context size"):
            self.model(torch.zeros((1, 17), dtype=torch.long))

    def test_generate_appends_requested_bytes(self) -> None:
        prompt = torch.tensor([[65, 66]])
        generated = self.model.generate(prompt, max_new_tokens=3, top_k=2)
        self.assertEqual(generated.shape, (1, 5))
        torch.testing.assert_close(generated[:, :2], prompt)

    def test_dataset_loading_is_compact_and_batches_are_model_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "sample.txt"
            path.write_bytes(bytes(range(64)))
            data = load_bytes(path, "training", context_size=8)

            self.assertEqual(data.dtype, torch.uint8)
            x, y = get_batch(data, batch_size=2, context_size=8, device=torch.device("cpu"))
            self.assertEqual(x.dtype, torch.long)
            self.assertEqual(y.dtype, torch.long)
            self.assertEqual(x.shape, (2, 8))
            self.assertEqual(y.shape, (2, 8))


if __name__ == "__main__":
    unittest.main()
