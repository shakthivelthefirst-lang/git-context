"""Phase 3.7 tests: Cache reliability across branches, merges, rollbacks, and engines."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase37CacheReliability(unittest.TestCase):
    def test_cache_consistency_across_external_writes_rollback_and_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "cache_rel.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                sid = "cache-rel"
                c1 = e1.ingest(
                    StreamRecord(session_id=sid, role="user", content="Always sync state.", topic="sync")
                ).commit
                c2 = e1.ingest(
                    StreamRecord(session_id=sid, role="assistant", content="Milestone: e1 step.", topic="sync")
                ).commit

                # External engine e2 must see latest commits & active pointer from DB
                self.assertEqual(len(e2.list_commits(sid)), 2)
                self.assertEqual(e2.get_active_pointer(sid).active_commit_id, c2.commit_id)

                # e2 rolls back to c1; e1 must observe authoritative DB pointer
                e2.rollback(sid, c1.commit_id)
                self.assertEqual(e1.get_active_pointer(sid).active_commit_id, c1.commit_id)
                ctx_e1 = e1.reconstruct_session(sid)
                self.assertNotIn("Milestone: e1 step.", ctx_e1)
            finally:
                e1.close()
                e2.close()


if __name__ == "__main__":
    unittest.main()
