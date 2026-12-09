"""Stage 3D UI tests: Branch Manager, Rollback, Historical Restart, and Persistence."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
# Branch Manager UI migrated to React in Phase 6
from backend.services.vcs_service import (
    build_branch_overview,
    compare_branches_ancestry,
    create_branch_safe,
    execute_rollback_safe,
    preview_branch_switch,
    preview_rollback,
    switch_branch_safe,
)


class TestUIStage3DBranchManager(unittest.TestCase):
    def test_branch_listing_creation_validation_switching_and_isolation(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "bm-1"
            c1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always validate.", topic="sec")
            ).commit
            c2 = engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: v1.", topic="api")
            ).commit

            # Invalid branch names rejected
            _, err_empty = create_branch_safe(engine, sid, "   ", c1.commit_id)
            self.assertIsNotNone(err_empty)
            _, err_bad_char = create_branch_safe(engine, sid, "bad branch!", c1.commit_id)
            self.assertIsNotNone(err_bad_char)
            _, err_bad_cid = create_branch_safe(engine, sid, "valid-name", "missing_cid")
            self.assertIsNotNone(err_bad_cid)

            # Historical branch creation
            br, err = create_branch_safe(engine, sid, "feature/v2", c1.commit_id)
            self.assertIsNone(err)
            self.assertEqual(br.head_commit_id, c1.commit_id)

            # Duplicate branch rejected
            _, err_dup = create_branch_safe(engine, sid, "feature/v2", c1.commit_id)
            self.assertIsNotNone(err_dup)

            # Preview & switch
            prev = preview_branch_switch(engine, sid, "feature/v2")
            self.assertEqual(prev["current_branch"], "main")
            self.assertEqual(prev["target_branch"], "feature/v2")
            ptr, err_sw = switch_branch_safe(engine, sid, "feature/v2")
            self.assertIsNone(err_sw)
            self.assertEqual(ptr.active_branch, "feature/v2")

            # Add commit on feature/v2; main remains at c2
            engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: v2.", topic="api")
            )
            overview = {b.name: b for b in build_branch_overview(engine, sid)}
            self.assertEqual(overview["main"].head_commit_id, c2.commit_id)
            self.assertTrue(overview["feature/v2"].is_active)

            comp = compare_branches_ancestry(engine, sid, "main", "feature/v2")
            self.assertEqual(comp.common_ancestor_id, c1.commit_id)
            self.assertEqual(len(comp.unique_to_a), 1)
            self.assertEqual(len(comp.unique_to_b), 1)
        finally:
            engine.close()

    def test_rollback_preserves_newer_commits_and_persists_across_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "rb_3d.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "bm-rb"
            c1 = e1.ingest(
                StreamRecord(session_id=sid, role="user", content="Always preserve safety.", topic="sec")
            ).commit
            c2 = e1.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: good.", topic="dev")
            ).commit
            c3 = e1.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Drifted step.", topic="dev")
            ).commit

            prev = preview_rollback(e1, sid, c1.commit_id)
            self.assertEqual(prev.current_head_id, c3.commit_id)
            self.assertLess(prev.historical_active_tokens, prev.current_active_tokens)

            # Invalid commit rollback fails cleanly
            _, bad_err = execute_rollback_safe(e1, sid, "nonexistent")
            self.assertIsNotNone(bad_err)

            ptr, err = execute_rollback_safe(e1, sid, c2.commit_id)
            self.assertIsNone(err)
            self.assertEqual(ptr.active_commit_id, c2.commit_id)
            self.assertEqual(len(e1.list_commits(sid)), 3)
            e1.close()

            # Restart and verify persistence
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                ptr2 = e2.get_active_pointer(sid)
                self.assertEqual(ptr2.active_commit_id, c2.commit_id)
                self.assertEqual(len(e2.list_commits(sid)), 3)
                ctx = e2.reconstruct_session(sid)
                self.assertIn("Milestone: good.", ctx)
                self.assertNotIn("Drifted step.", ctx)
            finally:
                e2.close()


if __name__ == "__main__":
    unittest.main()
