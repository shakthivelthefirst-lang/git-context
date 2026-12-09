"""Unit tests for token counting and metrics."""

import unittest

from gitcontext.tokenizer import DeterministicTokenCounter


class TestDeterministicTokenCounter(unittest.TestCase):
    def setUp(self) -> None:
        self.counter = DeterministicTokenCounter()

    def test_empty_string_returns_zero(self) -> None:
        self.assertEqual(self.counter.count_tokens(""), 0)

    def test_counts_words_and_punctuation(self) -> None:
        count = self.counter.count_tokens("Hello, world!")
        self.assertGreaterEqual(count, 4)

    def test_longer_text_has_more_tokens_than_short_summary(self) -> None:
        long_text = (
            "We executed the full integration pipeline across twelve microservices, "
            "inspected all HTTP response payloads, verified schema migrations, "
            "and confirmed that latency stayed under 120 milliseconds."
        )
        short_summary = "Integration pipeline passed; latency <120ms."
        self.assertGreater(
            self.counter.count_tokens(long_text),
            self.counter.count_tokens(short_summary),
        )

    def test_invalid_chars_per_subword_raises(self) -> None:
        with self.assertRaises(ValueError):
            DeterministicTokenCounter(chars_per_subword=0)


if __name__ == "__main__":
    unittest.main()
