"""Phase 2.5 Integration, Reliability, Edge-Case, and End-to-End Audit Tests."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import ContextCommit, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from gitcontext.vcs import DAGValidationError


class TestPhase25Audit(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_identical_diff_is_empty_and_invalid_reconstruct_raises(self) -> None:
        c1 = self.engine.ingest(
            StreamRecord(
                session_id="s-diff-id",
                role="user",
                content="Always log audit events.",
                topic="audit",
            )
        ).commit
        diff = self.engine.diff_commits(c1.commit_id, c1.commit_id)
        self.assertEqual(diff.added_record_ids, [])
        self.assertEqual(diff.removed_record_ids, [])
        self.assertEqual(diff.modified_summaries, [])
        self.assertEqual(diff.anchor_changes, {"added": [], "removed": []})
        self.assertEqual(diff.decision_changes, [])
        for v in diff.token_delta.values():
            self.assertEqual(v, 0)

        with self.assertRaises(ValueError):
            self.engine.reconstruct_at_commit("s-diff-id", "nonexistent_commit")

    def test_invalid_branch_switch_and_non_merge_multiparent_rejected(self) -> None:
        self.engine.ingest(
            StreamRecord(
                session_id="s-br-err",
                role="user",
                content="Always validate inputs.",
                topic="sec",
            )
        )
        with self.assertRaises(DAGValidationError):
            self.engine.switch_branch("s-br-err", "missing-branch")

        # Non-merge commit with 2 parents must fail DAG validation
        c1 = self.engine.list_commits("s-br-err")[0]
        c2 = self.engine.ingest(
            StreamRecord(
                session_id="s-br-err",
                role="assistant",
                content="Milestone: step 2.",
                topic="sec",
            )
        ).commit
        bad_id = ContextCommit.compute_commit_id(
            parent_commit_ids=[c1.commit_id, c2.commit_id],
            timestamp="2026-01-01T00:00:00Z",
            topic="sec",
            session_id="s-br-err",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
            is_merge=False,
        )
        self.engine.storage.save_commit(
            ContextCommit(
                commit_id=bad_id,
                parent_commit_ids=[c1.commit_id, c2.commit_id],
                timestamp="2026-01-01T00:00:00Z",
                topic="sec",
                session_id="s-br-err",
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
                is_merge=False,
            )
        )
        with self.assertRaises(DAGValidationError):
            self.engine.validate_dag("s-br-err")

    def test_merge_guards_self_unrelated_empty_resolution_and_no_double_count(self) -> None:
        base = self.engine.ingest(
            StreamRecord(
                session_id="s-mg",
                role="user",
                content="Always preserve user safety constraints.",
                topic="safety",
            )
        ).commit
        with self.assertRaises(DAGValidationError):
            self.engine.merge_branches("s-mg", "main", "main")

        self.engine.create_branch("s-mg", "b2", from_commit_id=base.commit_id)
        self.engine.switch_branch("s-mg", "b2")
        # Ingest identical anchor on b2 to verify deduplication on merge
        self.engine.ingest(
            StreamRecord(
                session_id="s-mg",
                role="user",
                content="Always preserve user safety constraints.",
                topic="safety",
            )
        )
        self.engine.switch_branch("s-mg", "main")
        self.engine.ingest(
            StreamRecord(
                session_id="s-mg",
                role="assistant",
                content="Milestone: main branch progress.",
                topic="core",
            )
        )

        # Empty resolution string rejected
        with self.assertRaises(DAGValidationError):
            self.engine.merge_branches("s-mg", "b2", "main", resolutions={"c1": "   "})

        merged = self.engine.merge_branches("s-mg", "b2", "main")
        self.assertTrue(merged.merged)
        metrics = self.engine.get_token_metrics("s-mg")
        # Duplicate anchor must not be double-counted
        self.assertEqual(
            metrics.final_active_tokens,
            metrics.retained_verbatim_tokens
            + metrics.distilled_summary_tokens
            + metrics.preserved_milestone_tokens,
        )
        self.assertEqual(
            merged.merge_commit.token_stats["final_active_tokens"],
            metrics.final_active_tokens,
        )

        # Unrelated history (no common ancestor) rejected by default
        c_unrel = self.engine.vcs.create_commit(
            session_id="s-mg",
            topic="orphan",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
            parent_commit_ids=[],
            branch_name="orphan-branch",
        )
        self.assertIsNotNone(c_unrel)
        with self.assertRaises(DAGValidationError):
            self.engine.merge_branches("s-mg", "orphan-branch", "main")

    def test_existing_phase1_sqlite_db_upgrades_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "phase1_legacy.db"
            conn = sqlite3.connect(db_path)
            conn.executescript(
                """
                CREATE TABLE original_records (
                    record_id TEXT PRIMARY KEY, session_id TEXT NOT NULL,
                    role TEXT NOT NULL, original_content TEXT NOT NULL,
                    topic TEXT NOT NULL, content_hash TEXT NOT NULL,
                    timestamp TEXT NOT NULL, metadata_json TEXT NOT NULL
                );
                INSERT INTO original_records VALUES (
                    'legacy-1', 'leg-sess', 'user', 'Always keep legacy data.',
                    'legacy', 'hash123', '2026-01-01T00:00:00Z', '{}'
                );
                """
            )
            conn.close()

            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                recs = engine.get_original_records("leg-sess")
                self.assertEqual(len(recs), 1)
                self.assertEqual(recs[0].content, "Always keep legacy data.")
            finally:
                engine.close()

    def test_full_17_step_end_to_end_scenario(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "e2e_audit.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "e2e-agent-session"

            # 1-5: Session start, anchors, topic conversations, sequential commits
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
                    content="Objective: build billing service. Milestone: invoice schema finalized.",
                    topic="billing",
                )
            ).commit
            e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="tool",
                    content="debug: running migration\nResult: 12 billing tests passed.",
                    topic="billing",
                )
            )

            # 6-7: Create second branch from c1 and diverge
            e1.create_branch(sid, "experiment", from_commit_id=c1.commit_id)
            e1.switch_branch(sid, "experiment")
            e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="user",
                    content="Never enable synchronous billing webhooks.",
                    topic="webhooks",
                )
            )
            e1.switch_branch(sid, "main")
            e1.ingest(
                StreamRecord(
                    session_id=sid,
                    role="user",
                    content="Always enable synchronous billing webhooks.",
                    topic="webhooks",
                )
            )

            # 8: Commit/branch diff
            diff = e1.diff_branches(sid, "main", "experiment")
            self.assertGreater(len(diff.added_record_ids), 0)
            self.assertGreater(len(diff.removed_record_ids), 0)

            # 9-10: Unresolved anchor conflict blocks merge
            blocked = e1.merge_branches(sid, "experiment", "main")
            self.assertFalse(blocked.merged)
            self.assertEqual(len(blocked.conflicts), 1)

            # 11-12: Resolve conflict explicitly and complete 2-parent merge
            cid = blocked.conflicts[0].conflict_id
            merged = e1.merge_branches(
                sid, "experiment", "main", resolutions={cid: "keep_both_flagged"}
            )
            self.assertTrue(merged.merged)
            self.assertEqual(len(merged.merge_commit.parent_commit_ids), 2)

            # 13-14: Roll back to c2 and reconstruct historical context
            e1.rollback(sid, c2.commit_id)
            hist_ctx = e1.reconstruct_session(sid)
            self.assertIn("invoice schema finalized", hist_ctx)
            self.assertNotIn("billing webhooks", hist_ctx)
            e1.close()

            # 15-17: Restart app, verify persistence, anchor integrity, and token accounting
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                self.assertTrue(e2.validate_dag(sid))
                ptr = e2.get_active_pointer(sid)
                self.assertEqual(ptr.active_commit_id, c2.commit_id)
                self.assertGreaterEqual(len(e2.list_commits(sid)), 6)
                branches = {b.name for b in e2.list_branches(sid)}
                self.assertEqual(branches, {"main", "experiment"})

                integrity = e2.verify_anchor_integrity(sid)
                self.assertEqual(integrity.hash_mismatches, [])
                metrics = e2.get_token_metrics(sid)
                self.assertEqual(
                    metrics.final_active_tokens,
                    metrics.retained_verbatim_tokens
                    + metrics.distilled_summary_tokens
                    + metrics.preserved_milestone_tokens,
                )
            finally:
                e2.close()


if __name__ == "__main__":
    unittest.main()
