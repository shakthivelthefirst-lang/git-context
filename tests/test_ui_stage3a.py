"""Stage 3A UI tests: Overview snapshot, empty DB, secret safety, and app execution."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend
from backend.services.overview_service import build_overview_snapshot, list_available_sessions


class TestUIStage3A(unittest.TestCase):
    def test_empty_database_returns_no_fabricated_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "empty_ui.db"
            self.assertEqual(list_available_sessions(str(db_path)), [])

            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                snap = build_overview_snapshot(engine, "empty-sess")
                self.assertTrue(snap.is_empty)
                self.assertEqual(snap.total_commits, 0)
                self.assertEqual(snap.total_branches, 0)
                self.assertEqual(snap.active_branch, "Not available")
                self.assertEqual(snap.head_commit_short, "Not available")
                self.assertIsNone(snap.original_context_tokens)
                self.assertIsNone(snap.token_reduction_pct)
                self.assertEqual(snap.recent_commits, [])
            finally:
                engine.close()

    def test_overview_snapshot_reflects_actual_sqlite_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "populated_ui.db"
            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                c1 = engine.ingest(
                    StreamRecord(
                        session_id="ui-sess",
                        role="user",
                        content="Always preserve safety constraints.",
                        topic="safety",
                    )
                ).commit
                engine.ingest(
                    StreamRecord(
                        session_id="ui-sess",
                        role="assistant",
                        content="Objective: build UI dashboard. Milestone: overview wired.",
                        topic="ui",
                    )
                )
                engine.ingest(
                    StreamRecord(
                        session_id="ui-sess",
                        role="tool",
                        content="debug: trace 1\ndebug: trace 2\nResult: 10 checks passed.",
                        topic="ui",
                    )
                )
                engine.create_branch("ui-sess", "feature-ui", from_commit_id=c1.commit_id)
            finally:
                engine.close()

            self.assertEqual(list_available_sessions(str(db_path)), ["ui-sess"])
            engine2 = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                snap = build_overview_snapshot(engine2, "ui-sess")
                self.assertFalse(snap.is_empty)
                self.assertEqual(snap.total_commits, 3)
                self.assertEqual(snap.total_branches, 2)
                self.assertEqual(snap.active_branch, "main")
                self.assertGreater(snap.active_context_tokens, 0)
                self.assertIsNotNone(snap.original_context_tokens)
                self.assertIsNotNone(snap.token_reduction_pct)
                self.assertEqual(snap.preserved_anchor_count, 1)
                self.assertEqual(snap.pruned_ephemera_count, 1)
                self.assertEqual(snap.decision_distribution["KEEP"], 1)
                self.assertEqual(snap.decision_distribution["SUMMARIZE"], 1)
                self.assertEqual(snap.decision_distribution["DISCARD"], 1)
                self.assertEqual(len(snap.recent_commits), 3)
                self.assertIn("PASS", snap.system_health["DAG Validation"])
            finally:
                engine2.close()

    def test_api_key_never_exposed_in_system_health(self) -> None:
        cfg = GitContextConfig(
            llm_provider="groq",
            llm_api_key="gsk_super_secret_key_should_never_leak",
            llm_model="openai/gpt-oss-20b",
        )
        engine = GitContextEngine(
            storage=SQLiteStorageBackend(":memory:"), config=cfg
        )
        try:
            snap = build_overview_snapshot(engine, "sec-sess")
            health_text = " ".join(snap.system_health.values())
            self.assertNotIn("gsk_super_secret_key", health_text)
            self.assertIn("groq", health_text)
            self.assertIn("not verified", health_text.lower())
        finally:
            engine.close()

    def test_fastapi_app_initializes_cleanly_without_streamlit(self) -> None:
        from fastapi.testclient import TestClient
        from backend.main import create_app

        with TestClient(create_app()) as client:
            res = client.get("/api/health")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["status"], "ok")

    def test_overview_snapshot_structure_and_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "render_ui.db"
            engine = GitContextEngine(storage=SQLiteStorageBackend(db_path))
            try:
                engine.ingest(
                    StreamRecord(
                        session_id="render-sess",
                        role="user",
                        content="Always validate inputs.",
                        topic="sec",
                    )
                )
                engine.ingest(
                    StreamRecord(
                        session_id="render-sess",
                        role="assistant",
                        content="Objective: verify Overview snapshot metrics.",
                        topic="ui",
                    )
                )
                snap = build_overview_snapshot(engine, "render-sess")
                self.assertFalse(snap.is_empty)
                self.assertEqual(snap.total_commits, 2)
                self.assertGreater(snap.active_context_tokens, 0)
            finally:
                engine.close()


if __name__ == "__main__":
    unittest.main()
