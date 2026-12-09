"""Stage 3C UI tests: Memory Inspector, Arbiter, Reconstruction, Comparison, and Safety."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import ArbiterAction, MemoryClass, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from backend.services.memory_service import (
    build_memory_snapshot,
    compare_commits_safe,
    filter_items,
    reconstruct_commit_context,
)
# Memory Inspector UI migrated to React in Phase 6


class TestUIStage3C(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_empty_memory_database_rendering(self) -> None:
        snap = build_memory_snapshot(self.engine, "empty-mem")
        self.assertEqual(snap.anchors, [])
        self.assertEqual(snap.summaries, [])
        self.assertEqual(snap.ephemera, [])
        self.assertEqual(snap.decisions, [])
        self.assertEqual(snap.anchors, [])

    def test_anchors_summaries_ephemera_arbiter_filters_and_purge_distinction(self) -> None:
        sid = "mem-full"
        anchor_text = "Always encrypt customer PII at rest and never log raw tokens."
        c1 = self.engine.ingest(
            StreamRecord(session_id=sid, role="user", content=anchor_text, topic="security")
        ).commit
        c2 = self.engine.ingest(
            StreamRecord(
                session_id=sid,
                role="assistant",
                content="Objective: build billing API. Milestone: invoice schema complete.",
                topic="billing",
            )
        ).commit
        c3 = self.engine.ingest(
            StreamRecord(
                session_id=sid,
                role="tool",
                content="debug: scanning\ndebug: loading\nResult: 15 billing checks passed.",
                topic="billing",
            )
        ).commit

        # Session isolation check
        self.engine.ingest(
            StreamRecord(session_id="other-sess", role="user", content="Always isolate.", topic="other")
        )

        # Before purge: ephemera should be MARKED_FOR_GC
        snap_before = build_memory_snapshot(self.engine, sid)
        self.assertEqual(len(snap_before.anchors), 1)
        self.assertEqual(snap_before.anchors[0].content, anchor_text)
        self.assertEqual(snap_before.anchors[0].integrity_status, "VERIFIED")
        self.assertEqual(snap_before.anchors[0].commit_id, c1.commit_id)
        self.assertEqual(len(snap_before.summaries), 2)  # assistant summary + pre-prune milestone
        self.assertEqual(len(snap_before.ephemera), 1)
        self.assertEqual(snap_before.ephemera[0].storage_status, "MARKED_FOR_GC")
        self.assertEqual(len(snap_before.decisions), 3)

        # After purge_ephemera: ephemera status becomes PURGED_FROM_ACTIVE_MEMORY
        self.engine.purge_ephemera(sid)
        snap_after = build_memory_snapshot(self.engine, sid)
        self.assertEqual(snap_after.ephemera[0].storage_status, "PURGED_FROM_ACTIVE_MEMORY")

        # Topic, commit, and action filters
        sec_anchors = filter_items(snap_after.anchors, topic="security")
        self.assertEqual(len(sec_anchors), 1)
        c2_summaries = filter_items(snap_after.summaries, commit_id=c2.commit_id)
        self.assertEqual(len(c2_summaries), 1)
        discard_decs = filter_items(snap_after.decisions, action=ArbiterAction.DISCARD.value)
        self.assertEqual(len(discard_decs), 1)
        self.assertEqual(discard_decs[0].commit_id, c3.commit_id)

        self.assertEqual(len(snap_after.decisions), 3)

    def test_anchor_integrity_mismatch_and_missing_content_handling(self) -> None:
        sid = "mem-tamper"
        res = self.engine.ingest(
            StreamRecord(
                session_id=sid,
                role="user",
                content="Always verify anchor integrity.",
                topic="integrity",
            )
        )
        # Simulate tampered compressed representation in DB
        self.engine.storage._conn.execute(
            "UPDATE compressed_representations SET compressed_content = 'TAMPERED' WHERE rep_id = ?",
            (res.outcome.representation.rep_id,),
        )
        snap = build_memory_snapshot(self.engine, sid)
        self.assertEqual(snap.anchors[0].integrity_status, "UNVERIFIED")

        # Simulate permanently purged original content for a DISCARD decision
        self.engine.storage._conn.commit()
        self.engine.storage._conn.execute("PRAGMA foreign_keys = OFF;")
        self.engine.storage._conn.execute(
            "DELETE FROM compressed_representations WHERE record_id = ?",
            (res.record.record_id,),
        )
        self.engine.storage._conn.execute(
            "DELETE FROM original_records WHERE record_id = ?",
            (res.record.record_id,),
        )
        self.engine.storage._conn.execute(
            "UPDATE arbiter_decisions SET assigned_class = ?, action = ? WHERE record_id = ?",
            (MemoryClass.PRUNED_EPHEMERA.value, ArbiterAction.DISCARD.value, res.record.record_id),
        )
        snap_missing = build_memory_snapshot(self.engine, sid)
        self.assertEqual(snap_missing.ephemera[0].storage_status, "PERMANENTLY_PURGED")

    def test_historical_reconstruction_comparison_and_no_backend_mutation(self) -> None:
        sid = "mem-hist"
        c1 = self.engine.ingest(
            StreamRecord(session_id=sid, role="user", content="Always preserve safety.", topic="safe")
        ).commit
        c2 = self.engine.ingest(
            StreamRecord(session_id=sid, role="assistant", content="Milestone: phase 2 active.", topic="dev")
        ).commit

        # Historical reconstruction at c1 must not include c2 and must not move HEAD
        view_c1 = reconstruct_commit_context(self.engine, sid, c1.commit_id)
        self.assertFalse(view_c1.is_current_head)
        self.assertEqual(len(view_c1.anchors), 1)
        self.assertEqual(len(view_c1.summaries), 0)

        view_c2 = reconstruct_commit_context(self.engine, sid, c2.commit_id)
        self.assertTrue(view_c2.is_current_head)
        self.assertEqual(len(view_c2.summaries), 1)
        self.assertGreater(view_c2.total_active_tokens, view_c1.total_active_tokens)

        # Commit comparison
        diff, err = compare_commits_safe(self.engine, c1.commit_id, c2.commit_id)
        self.assertIsNone(err)
        self.assertIsNotNone(diff)
        self.assertEqual(len(diff.added_record_ids), 1)

        bad_diff, bad_err = compare_commits_safe(self.engine, c1.commit_id, "missing_id")
        self.assertIsNone(bad_diff)
        self.assertIsNotNone(bad_err)

        # Ensure HEAD did not change
        ptr = self.engine.get_active_pointer(sid)
        self.assertEqual(ptr.active_commit_id, c2.commit_id)


if __name__ == "__main__":
    unittest.main()
