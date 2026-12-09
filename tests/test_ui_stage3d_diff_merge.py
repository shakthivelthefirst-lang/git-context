"""Stage 3D UI tests: Diff & Merge, Conflict Resolution, and History Preservation."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
# Diff & Merge UI migrated to React in Phase 6
from backend.services.vcs_service import execute_merge_safe, preview_merge


class TestUIStage3DDiffMerge(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_merge_preview_conflict_resolution_and_two_parent_merge(self) -> None:
        sid = "dm-1"
        base = self.engine.ingest(
            StreamRecord(session_id=sid, role="system", content="Base policy.", topic="db")
        ).commit

        self.engine.create_branch(sid, "alt", from_commit_id=base.commit_id)
        self.engine.switch_branch(sid, "alt")
        c_alt = self.engine.ingest(
            StreamRecord(
                session_id=sid,
                role="user",
                content="Never use synchronous database drivers.",
                topic="db",
            )
        ).commit

        self.engine.switch_branch(sid, "main")
        c_main = self.engine.ingest(
            StreamRecord(
                session_id=sid,
                role="user",
                content="Always use synchronous database drivers.",
                topic="db",
            )
        ).commit

        # Preview must not mutate branch heads
        prev = preview_merge(self.engine, sid, "alt", "main")
        self.assertIsNone(prev.error)
        self.assertEqual(prev.common_ancestor_id, base.commit_id)
        self.assertEqual(len(prev.conflicts), 1)
        self.assertEqual(
            self.engine.storage.get_branch(sid, "main").head_commit_id, c_main.commit_id
        )

        # Unresolved merge returns merged=False and leaves heads untouched
        res_blocked, err_blocked = execute_merge_safe(self.engine, sid, "alt", "main")
        self.assertIsNone(err_blocked)
        self.assertFalse(res_blocked.merged)
        self.assertEqual(
            self.engine.storage.get_branch(sid, "main").head_commit_id, c_main.commit_id
        )

        # Empty resolution rejected
        cid = prev.conflicts[0].conflict_id
        res_empty, err_empty = execute_merge_safe(
            self.engine, sid, "alt", "main", resolutions={cid: "   "}
        )
        self.assertIsNone(res_empty)
        self.assertIsNotNone(err_empty)

        # Explicit resolution succeeds with 2-parent merge commit
        res_ok, err_ok = execute_merge_safe(
            self.engine,
            sid,
            "alt",
            "main",
            resolutions={cid: "keep_both_with_review"},
        )
        self.assertIsNone(err_ok)
        self.assertTrue(res_ok.merged)
        self.assertEqual(
            res_ok.merge_commit.parent_commit_ids, [c_main.commit_id, c_alt.commit_id]
        )
        # Source branch head preserved
        self.assertEqual(
            self.engine.storage.get_branch(sid, "alt").head_commit_id, c_alt.commit_id
        )


if __name__ == "__main__":
    unittest.main()
