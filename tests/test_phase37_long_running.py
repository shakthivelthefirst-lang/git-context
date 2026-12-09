"""Phase 3.7 tests: Extended long-running session workload & resource stability."""

import tempfile
import time
import tracemalloc
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase37LongRunningSession(unittest.TestCase):
    def test_extended_workload_memory_db_growth_and_restart(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "long_run.db"
            tracemalloc.start()
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            sid = "long-sess"
            t0 = time.perf_counter()

            c_first = e1.ingest(
                StreamRecord(session_id=sid, role="user", content="Always preserve invariants.", topic="core")
            ).commit
            for i in range(1, 150):
                e1.ingest(
                    StreamRecord(
                        session_id=sid,
                        role="tool" if i % 4 == 0 else "assistant",
                        content=f"debug: {i}\nResult: step {i} ok." if i % 4 == 0 else f"Milestone {i}: done.",
                        topic=f"t-{i % 5}",
                    )
                )

            # Branch, diverge, diff, merge, rollback, restart
            e1.create_branch(sid, "side", from_commit_id=c_first.commit_id)
            e1.switch_branch(sid, "side")
            e1.ingest(StreamRecord(session_id=sid, role="assistant", content="Milestone: side.", topic="side"))
            e1.switch_branch(sid, "main")
            diff = e1.diff_branches(sid, "main", "side")
            self.assertGreater(len(diff.added_record_ids) + len(diff.removed_record_ids), 0)
            merged = e1.merge_branches(sid, "side", "main")
            self.assertTrue(merged.merged)
            e1.rollback(sid, c_first.commit_id)
            elapsed = time.perf_counter() - t0
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            e1.close()

            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                self.assertTrue(e2.validate_dag(sid, force_full=True))
                self.assertEqual(e2.get_active_pointer(sid).active_commit_id, c_first.commit_id)
                self.assertEqual(len(e2.list_commits(sid)), 152)
                self.assertLess(elapsed, 15.0)
                self.assertLess(peak_bytes, 64 * 1024 * 1024)
            finally:
                e2.close()


if __name__ == "__main__":
    unittest.main()
