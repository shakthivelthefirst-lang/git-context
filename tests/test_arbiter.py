"""Unit tests for the three memory classes and Compression Arbiter."""

import unittest

from gitcontext.arbiter import CompressionArbiter
from gitcontext.models import ArbiterAction, MemoryClass, StreamRecord
from gitcontext.providers import ExtractiveSummarizer, RuleBasedClassifier
from gitcontext.tokenizer import DeterministicTokenCounter


class TestCompressionArbiter(unittest.TestCase):
    def setUp(self) -> None:
        self.arbiter = CompressionArbiter(
            classifier=RuleBasedClassifier(),
            summarizer=ExtractiveSummarizer(max_chars=120),
            token_counter=DeterministicTokenCounter(),
        )

    def test_verbatim_anchor_preserves_exact_wording(self) -> None:
        instruction = "Never delete production tables and always require explicit confirmation."
        record = StreamRecord(
            session_id="s1",
            role="user",
            content=instruction,
            topic="safety",
        )
        outcome = self.arbiter.evaluate(record)

        self.assertEqual(outcome.decision.assigned_class, MemoryClass.VERBATIM_ANCHOR)
        self.assertEqual(outcome.decision.action, ArbiterAction.KEEP)
        self.assertEqual(outcome.representation.compressed_content, instruction)
        self.assertEqual(
            outcome.decision.resulting_tokens, outcome.decision.original_tokens
        )
        self.assertTrue(len(outcome.decision.reason) > 10)

    def test_distilled_summary_retains_working_context_and_reduces_tokens(self) -> None:
        verbose_turn = (
            "Objective: migrate the authentication service to OAuth2. "
            "We reviewed three candidate libraries and decided to use authlib because it "
            "supports PKCE out of the box. Progress: token refresh endpoint is implemented "
            "and passing local checks, while legacy session cleanup remains pending for next sprint. "
            "Additional background notes were discussed during the architecture review meeting."
        )
        record = StreamRecord(
            session_id="s1",
            role="assistant",
            content=verbose_turn,
            topic="auth",
        )
        outcome = self.arbiter.evaluate(record)

        self.assertEqual(outcome.decision.assigned_class, MemoryClass.DISTILLED_SUMMARY)
        self.assertEqual(outcome.decision.action, ArbiterAction.SUMMARIZE)
        self.assertLess(
            outcome.decision.resulting_tokens, outcome.decision.original_tokens
        )
        self.assertIn("Objective", outcome.representation.compressed_content)
        self.assertIn("Summarized", outcome.decision.reason.replace("Condensed", "Summarized"))

    def test_pruned_ephemera_records_reason_and_preserves_milestone(self) -> None:
        raw_tool_dump = (
            "stdout: running suite...\n"
            "debug: loading fixture A\n"
            "debug: loading fixture B\n"
            "Result: 42 unit tests passed and build succeeded.\n"
            "debug: cleaning temp files..."
        )
        record = StreamRecord(
            session_id="s1",
            role="tool",
            content=raw_tool_dump,
            topic="testing",
        )
        outcome = self.arbiter.evaluate(record)

        self.assertEqual(outcome.decision.assigned_class, MemoryClass.PRUNED_EPHEMERA)
        self.assertEqual(outcome.decision.action, ArbiterAction.DISCARD)
        self.assertEqual(outcome.decision.resulting_tokens, 0)
        self.assertIn("garbage collection", outcome.decision.reason.lower())
        self.assertIsNotNone(outcome.preserved_milestone)
        self.assertIn("42 unit tests passed", outcome.preserved_milestone.compressed_content)


if __name__ == "__main__":
    unittest.main()
