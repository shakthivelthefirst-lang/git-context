"""End-to-end unit tests for GitContextEngine pipeline, topic retrieval, and token metrics."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import MemoryClass, StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestGitContextEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_end_to_end_pipeline_and_measurable_token_reduction(self) -> None:
        records = [
            StreamRecord(
                session_id="sess-e2e",
                role="user",
                content="Always preserve user privacy constraints and never log secrets.",
                topic="security",
            ),
            StreamRecord(
                session_id="sess-e2e",
                role="assistant",
                content=(
                    "Objective: implement role-based access control for the API. "
                    "We evaluated several middleware patterns and decided to enforce JWT "
                    "scope validation at the gateway layer before reaching handlers. "
                    "The team also discussed legacy endpoint deprecation timelines and "
                    "documentation formatting conventions for internal developer guides."
                ),
                topic="auth",
            ),
            StreamRecord(
                session_id="sess-e2e",
                role="tool",
                content="\n".join(
                    [f"DEBUG trace line {i}: inspecting header payload..." for i in range(25)]
                ),
                topic="auth",
            ),
        ]
        self.engine.ingest_batch(records)

        metrics = self.engine.get_token_metrics("sess-e2e")
        self.assertGreater(metrics.original_tokens, 0)
        self.assertGreater(metrics.retained_verbatim_tokens, 0)
        self.assertGreater(metrics.distilled_summary_tokens, 0)
        self.assertGreater(metrics.pruned_tokens, 0)
        self.assertLess(metrics.final_active_tokens, metrics.original_tokens)
        self.assertGreater(metrics.reduction_percentage, 40.0)

        # Topic-based retrieval
        sec_reps = self.engine.retrieve_by_topic("sess-e2e", "security")
        self.assertEqual(len(sec_reps), 1)
        self.assertEqual(sec_reps[0].memory_class, MemoryClass.VERBATIM_ANCHOR)

        # Active context window respects budget while keeping anchors intact
        window = self.engine.assemble_active_context("sess-e2e", max_tokens=25)
        self.assertEqual(len(window.verbatim_anchors), 1)
        self.assertIn("never log secrets", window.verbatim_anchors[0].compressed_content)

    def test_invalid_stream_record_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            StreamRecord(session_id="", role="user", content="hello")
        with self.assertRaises(ValueError):
            StreamRecord(session_id="s1", role="", content="hello")


if __name__ == "__main__":
    unittest.main()
