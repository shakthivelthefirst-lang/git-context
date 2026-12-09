"""Stage 3D UI tests: System Metrics, Storage, Provider Safety, and Isolated Benchmark."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
# System Metrics UI migrated to React in Phase 6
from backend.services.vcs_service import build_system_metrics_snapshot, run_isolated_local_benchmark


class TestUIStage3DMetrics(unittest.TestCase):
    def test_empty_and_populated_system_metrics_and_secret_safety(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "metrics_3d.db"
            cfg = GitContextConfig(
                llm_provider="groq",
                llm_api_key="gsk_secret_do_not_expose_in_metrics",
                llm_model="openai/gpt-oss-20b",
            )
            engine = GitContextEngine(
                storage=SQLiteStorageBackend(db_path), config=cfg
            )
            try:
                empty_snap = build_system_metrics_snapshot(
                    engine, "empty-m", db_path=str(db_path)
                )
                self.assertTrue(empty_snap.is_empty)
                self.assertEqual(empty_snap.total_commits, 0)
                self.assertIn("not tested", empty_snap.connectivity_status.lower())
                self.assertNotIn("gsk_secret", empty_snap.connectivity_status)

                engine.ingest(
                    StreamRecord(
                        session_id="pop-m",
                        role="user",
                        content="Always preserve metrics accuracy.",
                        topic="obs",
                    )
                )
                engine.ingest(
                    StreamRecord(
                        session_id="pop-m",
                        role="assistant",
                        content="Milestone: metrics wired.",
                        topic="obs",
                    )
                )
                pop_snap = build_system_metrics_snapshot(
                    engine, "pop-m", db_path=str(db_path)
                )
                self.assertFalse(pop_snap.is_empty)
                self.assertEqual(pop_snap.total_commits, 2)
                self.assertEqual(pop_snap.total_branches, 1)
                self.assertGreater(pop_snap.db_size_bytes or 0, 0)
                self.assertEqual(pop_snap.counting_mode, "estimated")
            finally:
                engine.close()

    def test_isolated_local_benchmark_runs_cleanly(self) -> None:
        bench = run_isolated_local_benchmark(num_commits=20)
        self.assertEqual(bench["commits_measured"], 20.0)
        self.assertGreater(bench["commit_total_ms"], 0.0)
        self.assertGreaterEqual(bench["branch_merge_ms"], 0.0)


if __name__ == "__main__":
    unittest.main()
