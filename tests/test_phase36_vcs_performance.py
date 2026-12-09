"""Phase 3.6 tests: Merge with shared representations, rollback, and deep DAG."""

import unittest

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase36VCSPerformanceAndIntegrity(unittest.TestCase):
    def test_merge_and_rollback_with_delta_storage(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "p36-merge"
            c1 = engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always keep policy.", topic="sec")
            ).commit
            c2 = engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: main 1.", topic="dev")
            ).commit

            engine.create_branch(sid, "feat", from_commit_id=c1.commit_id)
            engine.switch_branch(sid, "feat")
            engine.ingest(
                StreamRecord(session_id=sid, role="assistant", content="Milestone: feat 1.", topic="dev")
            )

            engine.switch_branch(sid, "main")
            res = engine.merge_branches(sid, "feat", "main")
            self.assertTrue(res.merged)
            self.assertTrue(engine.validate_dag(sid, force_full=True))

            # Rollback to c2 preserves merge commit and reconstructs c2 cleanly
            engine.rollback(sid, c2.commit_id)
            ctx = engine.reconstruct_session(sid)
            self.assertIn("Milestone: main 1.", ctx)
            self.assertNotIn("Milestone: feat 1.", ctx)
            self.assertEqual(len(engine.list_commits(sid)), 4)
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
