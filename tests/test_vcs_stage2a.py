"""Stage 2A unit tests: Commit Engine, SHA-256 immutability, and DAG integrity."""

import sqlite3
import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import ContextCommit, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from gitcontext.vcs import DAGValidationError


class TestStage2ACommitAndDAG(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))

    def tearDown(self) -> None:
        self.engine.close()

    def test_sequential_commits_and_multiple_topics(self) -> None:
        r1 = self.engine.ingest(
            StreamRecord(
                session_id="s2a",
                role="user",
                content="Always enforce strict type checking.",
                topic="quality",
            )
        )
        r2 = self.engine.ingest(
            StreamRecord(
                session_id="s2a",
                role="assistant",
                content="Objective: design API endpoints. Milestone: auth routes drafted.",
                topic="api",
            )
        )
        r3 = self.engine.ingest(
            StreamRecord(
                session_id="s2a",
                role="tool",
                content="debug: running linter\nResult: 0 warnings.",
                topic="quality",
            )
        )

        commits = self.engine.list_commits("s2a")
        self.assertEqual(len(commits), 3)
        self.assertEqual(commits[0].parent_commit_ids, [])
        self.assertEqual(commits[1].parent_commit_ids, [commits[0].commit_id])
        self.assertEqual(commits[2].parent_commit_ids, [commits[1].commit_id])

        for c in commits:
            self.assertTrue(c.verify_hash())
            self.assertEqual(len(c.commit_id), 64)
            self.assertGreaterEqual(len(c.arbiter_decision_ids), 1)

        self.assertTrue(self.engine.validate_dag("s2a"))
        self.assertEqual(r1.commit.topic, "quality")
        self.assertEqual(r2.commit.topic, "api")
        self.assertEqual(r3.commit.topic, "quality")

    def test_immutable_commit_cannot_be_overwritten(self) -> None:
        res = self.engine.ingest(
            StreamRecord(
                session_id="s2a-imm",
                role="user",
                content="Never overwrite historical commits.",
                topic="vcs",
            )
        )
        commit = res.commit
        self.assertIsNotNone(commit)
        with self.assertRaises(sqlite3.IntegrityError):
            self.engine.storage.save_commit(commit)

    def test_dag_rejects_missing_parent_and_detects_tampering(self) -> None:
        with self.assertRaises(DAGValidationError):
            self.engine.vcs.create_commit(
                session_id="s2a-bad",
                topic="vcs",
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
                parent_commit_ids=["nonexistent_parent_hash"],
            )

        # Tampered commit hash detection
        bad_commit = ContextCommit(
            commit_id="tampered_hash_123",
            parent_commit_ids=[],
            timestamp="2026-01-01T00:00:00Z",
            topic="vcs",
            session_id="s2a-tamper",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
        )
        self.engine.storage.save_commit(bad_commit)
        with self.assertRaises(DAGValidationError):
            self.engine.validate_dag("s2a-tamper")

    def test_dag_cycle_prevention(self) -> None:
        c1 = self.engine.vcs.create_commit(
            session_id="s2a-cyc",
            topic="vcs",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
        )
        # Attempt to insert a commit whose parent is itself (cycle)
        cyc = ContextCommit(
            commit_id=ContextCommit.compute_commit_id(
                parent_commit_ids=[c1.commit_id],
                timestamp="2026-01-01T00:00:00Z",
                topic="vcs",
                session_id="s2a-cyc",
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
            ),
            parent_commit_ids=[],
            timestamp="2026-01-01T00:00:00Z",
            topic="vcs",
            session_id="s2a-cyc",
            record_ids=[],
            verbatim_anchor_ids=[],
            distilled_summary_ids=[],
            pruned_ephemera_ids=[],
            arbiter_decision_ids=[],
            token_stats={},
        )
        # Manually craft a self-cycle commit in storage to verify validate_dag catches cycles
        self_cyc_id = "a" * 64
        self.engine.storage._conn.execute(
            """
            INSERT INTO commits (
                commit_id, session_id, parent_commit_ids_json, timestamp, topic,
                record_ids_json, verbatim_anchor_ids_json, distilled_summary_ids_json,
                pruned_ephemera_ids_json, arbiter_decision_ids_json, token_stats_json,
                message, is_merge, merge_metadata_json
            ) VALUES (?, ?, ?, ?, ?, '[]', '[]', '[]', '[]', '[]', '{}', '', 0, '{}')
            """,
            (self_cyc_id, "s2a-cyc2", f'["{self_cyc_id}"]', "2026-01-01T00:00:00Z", "vcs"),
        )
        with self.assertRaises(DAGValidationError):
            self.engine.validate_dag("s2a-cyc2")


if __name__ == "__main__":
    unittest.main()
