"""Stage 2B unit tests: Branch Engine, Rollback, Restart, and Persistence."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestStage2BBranchAndRollback(unittest.TestCase):
    def test_branch_creation_isolation_switching_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "vcs_branch.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))

            c1 = e1.ingest(
                StreamRecord(
                    session_id="s2b",
                    role="user",
                    content="Always keep core API backward compatible.",
                    topic="api",
                )
            ).commit
            c2 = e1.ingest(
                StreamRecord(
                    session_id="s2b",
                    role="assistant",
                    content="Objective: add caching layer. Milestone: cache interface designed.",
                    topic="cache",
                )
            ).commit

            # Create branch from c1 (historical commit) and switch to it
            e1.create_branch("s2b", "alt-redis", from_commit_id=c1.commit_id)
            e1.switch_branch("s2b", "alt-redis")
            c3_alt = e1.ingest(
                StreamRecord(
                    session_id="s2b",
                    role="assistant",
                    content="Decision: use Redis cluster on alt-redis branch.",
                    topic="cache",
                )
            ).commit
            e1.close()

            # Reopen after simulated restart
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                branches = {b.name: b for b in e2.list_branches("s2b")}
                self.assertIn("main", branches)
                self.assertIn("alt-redis", branches)
                self.assertEqual(branches["main"].head_commit_id, c2.commit_id)
                self.assertEqual(branches["alt-redis"].head_commit_id, c3_alt.commit_id)

                # Main branch history must not contain alt-redis content
                main_ctx = e2.assemble_active_context("s2b", branch="main").render()
                alt_ctx = e2.assemble_active_context("s2b", branch="alt-redis").render()
                self.assertIn("cache interface designed", main_ctx)
                self.assertNotIn("Redis cluster", main_ctx)
                self.assertIn("Redis cluster", alt_ctx)
                self.assertNotIn("cache interface designed", alt_ctx)
            finally:
                e2.close()

    def test_rollback_preserves_newer_commits_and_supports_restart(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            c1 = engine.ingest(
                StreamRecord(
                    session_id="s2b-rb",
                    role="user",
                    content="Always validate user input.",
                    topic="security",
                )
            ).commit
            c2 = engine.ingest(
                StreamRecord(
                    session_id="s2b-rb",
                    role="assistant",
                    content="Objective: implement OAuth2 login. Milestone: token issuer ready.",
                    topic="auth",
                )
            ).commit
            c3 = engine.ingest(
                StreamRecord(
                    session_id="s2b-rb",
                    role="assistant",
                    content="Drifted plan: disable auth checks temporarily for speed.",
                    topic="auth",
                )
            ).commit

            # One-click rollback to c2 (before drift)
            ptr = engine.rollback("s2b-rb", c2.commit_id)
            self.assertEqual(ptr.active_commit_id, c2.commit_id)

            active_text = engine.reconstruct_session("s2b-rb")
            self.assertIn("token issuer ready", active_text)
            self.assertNotIn("Drifted plan", active_text)

            # Newer commit c3 must still exist in historical commits
            self.assertIsNotNone(engine.get_commit(c3.commit_id))
            self.assertEqual(len(engine.list_commits("s2b-rb")), 3)

            # Restart from c1 on a fresh branch
            restart_ptr = engine.restart_from_commit(
                "s2b-rb", c1.commit_id, new_branch_name="clean-restart"
            )
            self.assertEqual(restart_ptr.active_branch, "clean-restart")
            self.assertEqual(restart_ptr.active_commit_id, c1.commit_id)
            self.assertTrue(engine.validate_dag("s2b-rb"))
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
