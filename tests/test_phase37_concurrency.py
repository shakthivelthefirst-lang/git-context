"""Phase 3.7 tests: SQLite concurrency, multi-engine access, and read/write serialization."""

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


class TestPhase37Concurrency(unittest.TestCase):
    def test_multi_engine_concurrent_reads_and_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "concurrent.db"
            init_eng = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            init_eng.ingest(
                StreamRecord(
                    session_id="shared",
                    role="user",
                    content="Always keep policy.",
                    topic="core",
                )
            )
            init_eng.close()

            def writer_worker(worker_id: int) -> int:
                eng = GitContextEngine(storage=SQLiteStorageBackend(db_path))
                try:
                    sid = f"worker-{worker_id}"
                    for i in range(10):
                        eng.ingest(
                            StreamRecord(
                                session_id=sid,
                                role="assistant",
                                content=f"Milestone {worker_id}-{i}: done.",
                                topic="work",
                            )
                        )
                    return len(eng.list_commits(sid))
                finally:
                    eng.close()

            def reader_worker() -> int:
                eng = GitContextEngine(storage=SQLiteStorageBackend(db_path))
                try:
                    return len(eng.list_commits("shared"))
                finally:
                    eng.close()

            with ThreadPoolExecutor(max_workers=6) as pool:
                write_futs = [pool.submit(writer_worker, w) for w in range(4)]
                read_futs = [pool.submit(reader_worker) for _ in range(4)]

                for f in write_futs:
                    self.assertEqual(f.result(timeout=20), 10)
                for f in read_futs:
                    self.assertEqual(f.result(timeout=20), 1)

            verify_eng = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                ic, fk = verify_eng.storage.integrity_check()
                self.assertEqual(ic, "ok")
                self.assertEqual(fk, [])
                for w in range(4):
                    self.assertTrue(verify_eng.validate_dag(f"worker-{w}", force_full=True))
            finally:
                verify_eng.close()

    def test_single_engine_shared_across_threads_for_branch_and_read_ops(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "shared_threads.db"
            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                sid = "thread-safe"
                c1 = engine.ingest(
                    StreamRecord(session_id=sid, role="user", content="Always validate.", topic="sec")
                ).commit

                def create_br(idx: int) -> str:
                    br = engine.create_branch(sid, f"br-{idx}", from_commit_id=c1.commit_id)
                    return br.name

                with ThreadPoolExecutor(max_workers=4) as pool:
                    futs = [pool.submit(create_br, i) for i in range(6)]
                    names = [f.result(timeout=15) for f in futs]

                self.assertEqual(len(set(names)), 6)
                self.assertEqual(len(engine.list_branches(sid)), 7)  # main + 6 branches
            finally:
                engine.close()


if __name__ == "__main__":
    unittest.main()
