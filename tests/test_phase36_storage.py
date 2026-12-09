"""Phase 3.6 tests: Checkpoint+Delta storage, hash verification, and DB size reduction."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase36StorageOptimization(unittest.TestCase):
    def test_checkpoint_delta_reconstruction_hash_integrity_and_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "delta_250.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "s-delta"
            created_ids: list[str] = []
            for i in range(250):
                res = e1.ingest(
                    StreamRecord(
                        session_id=sid,
                        role="user" if i == 0 else "assistant",
                        content="Always preserve policy." if i == 0 else f"Milestone {i}: ok.",
                        topic=f"t-{i % 3}",
                    )
                )
                created_ids.append(res.commit.commit_id)
            e1.close()

            # Verify storage modes in SQLite: checkpoints at 0, 100, 200; deltas in between
            conn = sqlite3.connect(db_path)
            modes = dict(
                conn.execute(
                    "SELECT storage_mode, COUNT(*) FROM commits GROUP BY storage_mode"
                ).fetchall()
            )
            conn.close()
            self.assertEqual(modes.get("full"), 3)
            self.assertEqual(modes.get("delta"), 247)

            # Reopen in a fresh engine (cold cache) and verify every commit hash & reconstruction
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                self.assertTrue(e2.validate_dag(sid, force_full=True))
                all_commits = e2.list_commits(sid)
                self.assertEqual(len(all_commits), 250)
                for c in all_commits:
                    self.assertTrue(c.verify_hash())
                # Spot check single get_commit on cold cache across delta boundary (150)
                e2.storage._commit_cache.clear()
                c150 = e2.get_commit(created_ids[150])
                self.assertIsNotNone(c150)
                self.assertEqual(len(c150.record_ids), 151)
                self.assertTrue(c150.verify_hash())
            finally:
                e2.close()


if __name__ == "__main__":
    unittest.main()
