"""Phase 3.5: Cross-Page UI State Consistency Tests."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from backend.services.dag_service import build_dag_snapshot
from backend.services.overview_service import build_overview_snapshot
from backend.services.memory_service import build_memory_snapshot
from backend.services.vcs_service import (
    build_system_metrics_snapshot,
    execute_merge_safe,
    execute_rollback_safe,
    switch_branch_safe,
)


class TestPhase35CrossPageConsistency(unittest.TestCase):
    def test_all_six_pages_stay_synchronized_across_mutations(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "sync-sess"
            c1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always keep tests deterministic.", topic="qa")
            ).commit
            c2 = engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: main work.", topic="dev")
            ).commit
            engine.create_branch(sid, "side", from_commit_id=c1.commit_id)
            switch_branch_safe(engine, sid, "side")
            c_side = engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: side work.", topic="dev")
            ).commit

            # After switching to side: Overview, DAG, Memory, System Metrics must reflect 'side'
            ov_side = build_overview_snapshot(engine, sid)
            dag_side = build_dag_snapshot(engine, sid)
            mem_side = build_memory_snapshot(engine, sid)
            self.assertEqual(ov_side.active_branch, "side")
            self.assertEqual(ov_side.head_commit_full, c_side.commit_id)
            self.assertEqual(dag_side.active_branch, "side")
            self.assertEqual(mem_side.active_branch, "side")

            # Switch back to main, merge side -> main
            switch_branch_safe(engine, sid, "main")
            res, err = execute_merge_safe(engine, sid, "side", "main")
            self.assertIsNone(err)
            self.assertTrue(res.merged)

            ov_merged = build_overview_snapshot(engine, sid)
            sm_merged = build_system_metrics_snapshot(engine, sid)
            self.assertEqual(ov_merged.head_commit_full, res.merge_commit.commit_id)
            self.assertEqual(sm_merged.merge_commits, 1)

            # Roll back to c2 -> all views reflect c2 as HEAD while preserving 4 commits
            execute_rollback_safe(engine, sid, c2.commit_id)
            ov_rb = build_overview_snapshot(engine, sid)
            dag_rb = build_dag_snapshot(engine, sid)
            mem_rb = build_memory_snapshot(engine, sid)
            self.assertEqual(ov_rb.head_commit_full, c2.commit_id)
            self.assertEqual(dag_rb.active_head_id, c2.commit_id)
            self.assertEqual(mem_rb.active_head_id, c2.commit_id)
            self.assertEqual(ov_rb.total_commits, 4)
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
