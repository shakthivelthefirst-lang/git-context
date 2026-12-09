"""Stage 2C unit tests: Diff Engine and Non-Destructive Merge Engine."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestStage2CDiffAndMerge(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_diff_commits_and_branches(self) -> None:
        c1 = self.engine.ingest(
            StreamRecord(
                session_id="s2c-diff",
                role="user",
                content="Always keep audit trails intact.",
                topic="audit",
            )
        ).commit

        self.engine.create_branch("s2c-diff", "feature-x", from_commit_id=c1.commit_id)
        self.engine.switch_branch("s2c-diff", "feature-x")
        rec_feat = StreamRecord(
            session_id="s2c-diff",
            role="assistant",
            content="Milestone: feature-x prototype implemented.",
            topic="feature",
        )
        c_feat = self.engine.ingest(rec_feat).commit

        self.engine.switch_branch("s2c-diff", "main")
        rec_main = StreamRecord(
            session_id="s2c-diff",
            role="user",
            content="Never skip input validation on public endpoints.",
            topic="security",
        )
        c_main = self.engine.ingest(rec_main).commit

        diff = self.engine.diff_branches("s2c-diff", "main", "feature-x")
        self.assertIn(rec_feat.record_id, diff.added_record_ids)
        self.assertIn(rec_main.record_id, diff.removed_record_ids)
        self.assertIn("Never skip input validation on public endpoints.", diff.anchor_changes["removed"])
        self.assertGreaterEqual(len(diff.decision_changes), 2)
        self.assertIn("final_active_tokens", diff.token_delta)

        # Direct commit diff
        c_diff = self.engine.diff_commits(c1.commit_id, c_feat.commit_id)
        self.assertEqual(c_diff.added_record_ids, [rec_feat.record_id])
        self.assertEqual(c_diff.removed_record_ids, [])
        self.assertGreater(c_diff.token_delta["final_active_tokens"], 0)

    def test_clean_non_destructive_merge_creates_two_parent_commit(self) -> None:
        base = self.engine.ingest(
            StreamRecord(
                session_id="s2c-merge",
                role="user",
                content="Always preserve user constraints.",
                topic="core",
            )
        ).commit

        self.engine.create_branch("s2c-merge", "branch-a", from_commit_id=base.commit_id)
        self.engine.switch_branch("s2c-merge", "branch-a")
        c_a = self.engine.ingest(
            StreamRecord(
                session_id="s2c-merge",
                role="assistant",
                content="Milestone: branch-a implemented caching.",
                topic="cache",
            )
        ).commit

        self.engine.switch_branch("s2c-merge", "main")
        c_main = self.engine.ingest(
            StreamRecord(
                session_id="s2c-merge",
                role="user",
                content="Always log security events.",
                topic="security",
            )
        ).commit

        result = self.engine.merge_branches("s2c-merge", "branch-a", "main")
        self.assertTrue(result.merged)
        self.assertEqual(result.conflicts, [])
        self.assertEqual(result.common_ancestor_id, base.commit_id)
        self.assertIsNotNone(result.merge_commit)
        self.assertTrue(result.merge_commit.is_merge)
        self.assertEqual(
            result.merge_commit.parent_commit_ids, [c_main.commit_id, c_a.commit_id]
        )

        # Both anchors and branch-a summary are preserved; branch-a head untouched
        merged_ctx = self.engine.assemble_active_context("s2c-merge", branch="main").render()
        self.assertIn("Always preserve user constraints.", merged_ctx)
        self.assertIn("Always log security events.", merged_ctx)
        self.assertIn("branch-a implemented caching", merged_ctx)

        branches = {b.name: b for b in self.engine.list_branches("s2c-merge")}
        self.assertEqual(branches["branch-a"].head_commit_id, c_a.commit_id)
        self.assertTrue(self.engine.validate_dag("s2c-merge"))

    def test_merge_conflict_requires_user_resolution_and_preserves_anchors(self) -> None:
        base = self.engine.ingest(
            StreamRecord(
                session_id="s2c-conf",
                role="system",
                content="Base system policy.",
                topic="db",
            )
        ).commit

        self.engine.create_branch("s2c-conf", "alt", from_commit_id=base.commit_id)
        self.engine.switch_branch("s2c-conf", "alt")
        self.engine.ingest(
            StreamRecord(
                session_id="s2c-conf",
                role="user",
                content="Never use synchronous database drivers.",
                topic="db",
            )
        )

        self.engine.switch_branch("s2c-conf", "main")
        self.engine.ingest(
            StreamRecord(
                session_id="s2c-conf",
                role="user",
                content="Always use synchronous database drivers.",
                topic="db",
            )
        )

        blocked = self.engine.merge_branches("s2c-conf", "alt", "main")
        self.assertFalse(blocked.merged)
        self.assertIsNone(blocked.merge_commit)
        self.assertEqual(len(blocked.conflicts), 1)
        self.assertEqual(blocked.conflicts[0].conflict_type, "anchor_conflict")

        # Resolve explicitly and re-run merge
        cid = blocked.conflicts[0].conflict_id
        resolved = self.engine.merge_branches(
            "s2c-conf",
            "alt",
            "main",
            resolutions={cid: "keep_both_with_review"},
        )
        self.assertTrue(resolved.merged)
        self.assertIsNotNone(resolved.merge_commit)
        self.assertEqual(len(resolved.preserved_anchor_ids), 3)
        self.assertTrue(self.engine.validate_dag("s2c-conf"))


if __name__ == "__main__":
    unittest.main()
