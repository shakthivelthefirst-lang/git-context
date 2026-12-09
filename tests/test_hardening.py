"""Phase 1.5 hardening, integrity, summarization, recovery, and accounting tests."""

import sqlite3
import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import MemoryClass, StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase15Hardening(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_verbatim_anchor_integrity_duplicates_and_conflicts(self) -> None:
        a1 = StreamRecord(
            session_id="s-anch",
            role="user",
            content="Always use parameterized SQL queries for database access.",
            topic="security",
        )
        a1_dup = StreamRecord(
            session_id="s-anch",
            role="user",
            content="Always use parameterized SQL queries for database access.",
            topic="security",
        )
        a2_conflict = StreamRecord(
            session_id="s-anch",
            role="user",
            content="Never use parameterized SQL queries in prototype scripts.",
            topic="security",
        )
        self.engine.ingest_batch([a1, a1_dup, a2_conflict])

        report = self.engine.verify_anchor_integrity("s-anch")
        self.assertEqual(report.total_anchors, 3)
        self.assertEqual(report.valid_anchors, 3)
        self.assertEqual(report.hash_mismatches, [])
        self.assertEqual(report.duplicate_anchors, 1)
        self.assertEqual(len(report.conflicts), 1)
        self.assertIn("parameterized", report.conflicts[0].reason.lower())
        self.assertIn("queries", report.conflicts[0].reason.lower())

        # Active context deduplicates identical anchor while keeping both distinct anchors
        window = self.engine.assemble_active_context("s-anch")
        self.assertEqual(len(window.verbatim_anchors), 2)

    def test_pruned_ephemera_recovery_and_gc_protection(self) -> None:
        anchor = StreamRecord(
            session_id="s-recov",
            role="system",
            content="Safety constraint: never delete audit logs.",
            topic="audit",
        )
        tool_rec = StreamRecord(
            session_id="s-recov",
            role="tool",
            content="debug: scanning...\nMilestone: 12 records verified.\ndebug: done.",
            topic="audit",
        )
        self.engine.ingest_batch([anchor, tool_rec])

        purged = self.engine.purge_ephemera("s-recov")
        self.assertEqual(purged, 1)

        # Protected anchor & original records & milestone survive GC
        self.assertEqual(len(self.engine.get_original_records("s-recov")), 2)
        recovered = self.engine.get_record_by_id(tool_rec.record_id)
        self.assertIsNotNone(recovered)
        self.assertIn("scanning...", recovered.content)
        pruned = self.engine.get_pruned_records("s-recov")
        self.assertEqual(len(pruned), 1)
        self.assertEqual(pruned[0].record_id, tool_rec.record_id)

        window = self.engine.assemble_active_context("s-recov")
        self.assertEqual(len(window.verbatim_anchors), 1)
        self.assertEqual(len(window.distilled_summaries), 1)

    def test_token_accounting_no_double_counting(self) -> None:
        self.engine.ingest_batch(
            [
                StreamRecord(
                    session_id="s-tok",
                    role="user",
                    content="Always keep responses concise.",
                    topic="style",
                ),
                StreamRecord(
                    session_id="s-tok",
                    role="assistant",
                    content="Objective: build token accounting. Decision: track milestones separately.",
                    topic="metrics",
                ),
                StreamRecord(
                    session_id="s-tok",
                    role="tool",
                    content="debug: step 1\ndebug: step 2\nResult: all checks passed.",
                    topic="metrics",
                ),
            ]
        )
        metrics = self.engine.get_token_metrics("s-tok")
        self.assertEqual(metrics.counting_method, "estimated")
        self.assertGreater(metrics.preserved_milestone_tokens, 0)
        self.assertEqual(
            metrics.final_active_tokens,
            metrics.retained_verbatim_tokens
            + metrics.distilled_summary_tokens
            + metrics.preserved_milestone_tokens,
        )

    def test_multi_session_isolation_and_duplicate_record_id_rejection(self) -> None:
        r1 = StreamRecord(
            record_id="fixed-id-1",
            session_id="sess-A",
            role="user",
            content="Always isolate session A.",
            topic="isolation",
        )
        r2 = StreamRecord(
            session_id="sess-B",
            role="user",
            content="Always isolate session B.",
            topic="isolation",
        )
        self.engine.ingest(r1)
        self.engine.ingest(r2)

        self.assertIn("session A", self.engine.reconstruct_session("sess-A"))
        self.assertNotIn("session B", self.engine.reconstruct_session("sess-A"))

        # Duplicate record_id must fail atomically without corrupting storage
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.ingest(r1)

    def test_summarization_preserves_direction_change_and_unresolved_tasks(self) -> None:
        complex_turn = (
            "Objective: build a distributed cache layer. "
            "Initially we considered Memcached, but we switched to Redis instead for persistence. "
            "Milestone: connection pool implemented and verified. "
            "Unresolved: cluster failover testing remains pending for next sprint. "
            "Additional casual discussion about office coffee machines was skipped."
        )
        rec = StreamRecord(
            session_id="s-sum",
            role="assistant",
            content=complex_turn,
            topic="cache",
        )
        res = self.engine.ingest(rec)
        summary = res.outcome.representation.compressed_content
        self.assertIn("Objective", summary)
        self.assertIn("Redis", summary)
        self.assertIn("Unresolved", summary)


if __name__ == "__main__":
    unittest.main()
