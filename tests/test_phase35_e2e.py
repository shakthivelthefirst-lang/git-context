"""Phase 3.5: Complete 25-step deterministic End-to-End workflow test."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import ArbiterAction, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from backend.services.dag_service import build_dag_snapshot, compute_ancestors
from backend.services.overview_service import build_overview_snapshot
from backend.services.memory_service import build_memory_snapshot, reconstruct_commit_context
from backend.services.vcs_service import (
    build_branch_overview,
    build_system_metrics_snapshot,
    compare_branches_ancestry,
    create_branch_safe,
    execute_merge_safe,
    execute_rollback_safe,
    preview_merge,
    switch_branch_safe,
)


class TestPhase35EndToEndWorkflow(unittest.TestCase):
    def test_25_step_deterministic_workflow_and_restart_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "phase35_e2e.db"
            # 1-2: Initialize fresh DB and session
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "p35-e2e"

            # 3-7: Add anchor, summaries, ephemera -> sequential commits
            c1 = e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="user",
                    content="Always keep customer PII encrypted at rest.",
                    topic="security",
                )
            ).commit
            c2 = e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="assistant",
                    content="Objective: build billing engine. Milestone: invoice schema complete.",
                    topic="billing",
                )
            ).commit
            c3 = e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="tool",
                    content="debug: trace A\ndebug: trace B\nResult: 18 billing tests passed.",
                    topic="billing",
                )
            ).commit

            # 8-10: Create second branch from c1, diverge on both branches, switch
            br, err = create_branch_safe(e1, sid, "alt-webhooks", c1.commit_id)
            self.assertIsNone(err)
            self.assertEqual(br.head_commit_id, c1.commit_id)

            _, err_sw = switch_branch_safe(e1, sid, "alt-webhooks")
            self.assertIsNone(err_sw)
            c_alt = e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="user",
                    content="Never enable synchronous billing webhooks.",
                    topic="webhooks",
                )
            ).commit

            switch_branch_safe(e1, sid, "main")
            c_main = e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="user",
                    content="Always enable synchronous billing webhooks.",
                    topic="webhooks",
                )
            ).commit

            # 11-15: Inspect branch-specific memory, DAG, anchors, summaries, pruned, arbiter
            alt_ctx = e1.assemble_active_context(sid, branch="alt-webhooks").render()
            main_ctx = e1.assemble_active_context(sid, branch="main").render()
            self.assertIn("Never enable synchronous", alt_ctx)
            self.assertNotIn("Always enable synchronous", alt_ctx)
            self.assertIn("Always enable synchronous", main_ctx)

            dag = build_dag_snapshot(e1, sid)
            self.assertEqual(len(dag.nodes), 5)
            self.assertEqual(len(dag.branches), 2)
            self.assertIn(c1.commit_id, compute_ancestors(c_alt.commit_id, dag.nodes_by_id))

            mem = build_memory_snapshot(e1, sid)
            self.assertEqual(len(mem.anchors), 3)
            self.assertTrue(all(a.integrity_status == "VERIFIED" for a in mem.anchors))
            self.assertEqual(len(mem.summaries), 2)  # billing summary + pre-prune milestone
            self.assertEqual(len(mem.ephemera), 1)
            self.assertEqual(mem.ephemera[0].storage_status, "MARKED_FOR_GC")
            self.assertEqual(
                sum(1 for d in mem.decisions if d.action == ArbiterAction.DISCARD), 1
            )

            # 16-18: Compare commits, compare branches, generate merge preview
            cdiff = e1.diff_commits(c1.commit_id, c_main.commit_id)
            self.assertGreater(len(cdiff.added_record_ids), 0)
            bcomp = compare_branches_ancestry(e1, sid, "main", "alt-webhooks")
            self.assertEqual(bcomp.common_ancestor_id, c1.commit_id)

            m_prev = preview_merge(e1, sid, "alt-webhooks", "main")
            self.assertIsNone(m_prev.error)
            self.assertEqual(len(m_prev.conflicts), 1)
            # Preview must not create a merge commit
            self.assertEqual(len(e1.list_commits(sid)), 5)

            # 19-22: Genuine merge conflict -> resolve explicitly -> 2-parent merge -> both histories intact
            cid = m_prev.conflicts[0].conflict_id
            m_res, m_err = execute_merge_safe(
                e1, sid, "alt-webhooks", "main", resolutions={cid: "keep_both_flagged"}
            )
            self.assertIsNone(m_err)
            self.assertTrue(m_res.merged)
            self.assertEqual(
                m_res.merge_commit.parent_commit_ids, [c_main.commit_id, c_alt.commit_id]
            )
            self.assertEqual(
                e1.storage.get_branch(sid, "alt-webhooks").head_commit_id, c_alt.commit_id
            )

            # 23-24: Roll back to historical commit c2, verify newer commits remain
            rb_ptr, rb_err = execute_rollback_safe(e1, sid, c2.commit_id)
            self.assertIsNone(rb_err)
            self.assertEqual(rb_ptr.active_commit_id, c2.commit_id)
            self.assertEqual(len(e1.list_commits(sid)), 6)
            hist_view = reconstruct_commit_context(e1, sid, c2.commit_id)
            self.assertTrue(hist_view.is_current_head)
            self.assertEqual(len(hist_view.anchors), 1)
            e1.close()

            # 25: Restart application and verify persistence in DB & UI snapshots
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                self.assertTrue(e2.validate_dag(sid))
                ov = build_overview_snapshot(e2, sid)
                self.assertEqual(ov.total_commits, 6)
                self.assertEqual(ov.total_branches, 2)
                self.assertEqual(ov.head_commit_full, c2.commit_id)

                sm = build_system_metrics_snapshot(e2, sid, db_path=str(db_path))
                self.assertEqual(sm.merge_commits, 1)
                self.assertGreater(sm.db_size_bytes or 0, 0)
                br_ov = {b.name: b for b in build_branch_overview(e2, sid)}
                self.assertEqual(br_ov["alt-webhooks"].head_commit_id, c_alt.commit_id)
            finally:
                e2.close()


if __name__ == "__main__":
    unittest.main()
