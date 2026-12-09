"""Phase 3.7 tests: Atomicity, Failure Injection, and DAG Corruption Detection."""

import sqlite3
import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import Branch, ContextCommit, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from gitcontext.vcs import DAGValidationError


class TestPhase37FailureRecovery(unittest.TestCase):
    def test_atomic_commit_rollback_on_injected_branch_failure(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "atom-1"
            c1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always keep atomicity.", topic="tx")
            ).commit

            # Inject a trigger that fails branch updates to simulate mid-transaction crash
            engine.storage._conn.execute(
                """
                CREATE TRIGGER fail_branch_update
                BEFORE UPDATE ON branches
                BEGIN
                    SELECT RAISE(ABORT, 'injected branch failure');
                END;
                """
            )

            with self.assertRaises(sqlite3.Error):
                engine.ingest(
                    StreamRecord(
                        session_id=sid,
                        role="assistant",
                        content="Milestone: should roll back atomically.",
                        topic="tx",
                    )
                )

            # Commit table must NOT contain an orphaned commit from the failed transaction
            commits = engine.list_commits(sid)
            self.assertEqual(len(commits), 1)
            self.assertEqual(commits[0].commit_id, c1.commit_id)
            self.assertEqual(engine.get_active_pointer(sid).active_commit_id, c1.commit_id)
        finally:
            engine.close()

    def test_dag_and_corrupted_branch_pointer_detection(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "corrupt-det"
            c1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always detect corruption.", topic="dag")
            ).commit
            # Corrupted branch pointer pointing to nonexistent commit
            engine.storage.save_branch(
                Branch(session_id=sid, name="broken-br", head_commit_id="deadbeef" * 8)
            )
            with self.assertRaises(DAGValidationError):
                engine.vcs.get_commit_history("deadbeef" * 8)

            # Tampered commit hash is detected and never silently repaired
            bad = ContextCommit(
                commit_id="0" * 64,
                parent_commit_ids=[c1.commit_id],
                timestamp="2026-01-01T00:00:00Z",
                topic="dag",
                session_id=sid,
                record_ids=[],
                verbatim_anchor_ids=[],
                distilled_summary_ids=[],
                pruned_ephemera_ids=[],
                arbiter_decision_ids=[],
                token_stats={},
            )
            engine.storage.save_commit(bad)
            with self.assertRaises(DAGValidationError):
                engine.validate_dag(sid, force_full=True)
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
