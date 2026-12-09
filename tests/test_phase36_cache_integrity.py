"""Phase 3.6 tests: Bounded cache eviction, invalidation, and multi-engine safety."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.engine import GitContextEngine
from gitcontext.models import ContextCommit, StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from gitcontext.vcs import DAGValidationError


class TestPhase36CacheIntegrity(unittest.TestCase):
    def test_validate_dag_cache_invalidated_on_direct_tampered_insert(self) -> None:
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"))
        try:
            sid = "cache-inv"
            engine.ingest(
                StreamRecord(session_id=sid, role="user", content="Always validate.", topic="sec")
            )
            self.assertTrue(engine.validate_dag(sid))
            # Second call hits cache
            self.assertTrue(engine.validate_dag(sid))

            # Direct tampered commit insert must invalidate cache via (session, count, last_cid)
            bad = ContextCommit(
                commit_id="f" * 64,
                parent_commit_ids=[],
                timestamp="2026-01-01T00:00:00Z",
                topic="sec",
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
                engine.validate_dag(sid)
        finally:
            engine.close()

    def test_multiple_engine_instances_and_purge_cache_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "multi_eng.db"
            e1 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            e2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                sid = "multi"
                c1 = e1.ingest(
                    StreamRecord(
                        session_id=sid,
                        role="tool",
                        content="debug: x\nResult: ok.",
                        topic="ops",
                    )
                ).commit
                # e2 reads commit created by e1
                fetched = e2.get_commit(c1.commit_id)
                self.assertIsNotNone(fetched)
                self.assertTrue(fetched.verify_hash())

                # Purge clears representation cache cleanly
                purged = e1.purge_ephemera(sid)
                self.assertEqual(purged, 1)
                self.assertEqual(len(e1.storage._rep_cache), 0)
            finally:
                e1.close()
                e2.close()


if __name__ == "__main__":
    unittest.main()
