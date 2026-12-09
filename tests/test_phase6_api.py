"""Stage 6B API tests for health, overview, branches, rollback, diff/merge, benchmarks, metrics, and settings."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.models import StreamRecord
from gitcontext.storage import SQLiteStorageBackend


def _seed_two_branch_repo(db_path: str, session_id: str = "api-sess") -> dict[str, str]:
    engine = GitContextEngine(
        storage=SQLiteStorageBackend(db_path),
        config=GitContextConfig(llm_provider="offline", llm_model="rule-based"),
    )
    try:
        r1 = engine.ingest(
            StreamRecord(
                session_id=session_id,
                role="user",
                content="Always use PostgreSQL for production data.",
                topic="architecture",
                metadata={"explicit_important": True},
            )
        )
        r2 = engine.ingest(
            StreamRecord(
                session_id=session_id,
                role="assistant",
                content="Milestone: Database schema and migration runner initialized.",
                topic="architecture",
            )
        )
        engine.create_branch(session_id, "feature/orm", from_commit_id=r1.commit.commit_id)
        engine.switch_branch(session_id, "feature/orm")
        r3 = engine.ingest(
            StreamRecord(
                session_id=session_id,
                role="user",
                content="Always use ORM.",
                topic="orm",
                metadata={"explicit_important": True},
            )
        )
        engine.switch_branch(session_id, "main")
        r4 = engine.ingest(
            StreamRecord(
                session_id=session_id,
                role="user",
                content="Never use ORM.",
                topic="orm",
                metadata={"explicit_important": True},
            )
        )
        return {
            "c1": r1.commit.commit_id,
            "c2": r2.commit.commit_id,
            "c3": r3.commit.commit_id,
            "c4": r4.commit.commit_id,
        }
    finally:
        engine.close()


class Phase6APITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "test_api.db")
        self.commits = _seed_two_branch_repo(self.db_path)
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_health_overview_metrics_benchmarks_settings(self) -> None:
        res_health = self.client.get("/api/health", params={"db_path": self.db_path})
        self.assertEqual(res_health.status_code, 200)
        self.assertEqual(res_health.json()["status"], "ok")

        res_ov = self.client.get(
            "/api/overview",
            params={"db_path": self.db_path, "session_id": "api-sess"},
        )
        self.assertEqual(res_ov.status_code, 200)
        ov = res_ov.json()
        self.assertEqual(ov["active_branch"], "main")
        self.assertGreaterEqual(ov["total_commits"], 3)

        res_metrics = self.client.get(
            "/api/metrics",
            params={"db_path": self.db_path, "session_id": "api-sess"},
        )
        self.assertEqual(res_metrics.status_code, 200)
        self.assertGreaterEqual(res_metrics.json()["total_branches"], 2)

        res_bench = self.client.get("/api/benchmarks")
        self.assertEqual(res_bench.status_code, 200)
        self.assertIn("available", res_bench.json())

        res_settings = self.client.get("/api/settings", params={"db_path": self.db_path})
        self.assertEqual(res_settings.status_code, 200)
        self.assertTrue(res_settings.json()["security"]["secrets_redacted"])

    def test_branch_create_switch_diff_merge_and_rollback(self) -> None:
        # Create branch
        res_create = self.client.post(
            "/api/branches",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"branch_name": "hotfix/test", "from_commit_id": self.commits["c1"]},
        )
        self.assertEqual(res_create.status_code, 201)

        # Switch branch preview + execute
        res_prev = self.client.get(
            "/api/branches/switch-preview",
            params={"db_path": self.db_path, "session_id": "api-sess", "target_branch": "hotfix/test"},
        )
        self.assertEqual(res_prev.status_code, 200)

        res_sw = self.client.post(
            "/api/branches/switch",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"branch_name": "hotfix/test"},
        )
        self.assertEqual(res_sw.status_code, 200)
        self.assertEqual(res_sw.json()["pointer"]["active_branch"], "hotfix/test")

        # Switch back to main
        self.client.post(
            "/api/branches/switch",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"branch_name": "main"},
        )

        # Diff commits and branches
        res_dc = self.client.get(
            "/api/diff/commits",
            params={
                "db_path": self.db_path,
                "base_commit_id": self.commits["c1"],
                "target_commit_id": self.commits["c4"],
            },
        )
        self.assertEqual(res_dc.status_code, 200)
        self.assertIn("diff", res_dc.json())

        res_db = self.client.get(
            "/api/diff/branches",
            params={
                "db_path": self.db_path,
                "session_id": "api-sess",
                "branch_a": "main",
                "branch_b": "feature/orm",
            },
        )
        self.assertEqual(res_db.status_code, 200)

        # Merge preview should detect Always use ORM vs Never use ORM conflict
        res_mp = self.client.post(
            "/api/merge/preview",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"source_branch": "feature/orm", "target_branch": "main"},
        )
        self.assertEqual(res_mp.status_code, 200)
        conflicts = res_mp.json()["conflicts"]
        self.assertGreaterEqual(len(conflicts), 1)

        # Resolve explicitly and execute merge
        resolutions = {c["conflict_id"]: "keep_both" for c in conflicts}
        res_me = self.client.post(
            "/api/merge/execute",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={
                "source_branch": "feature/orm",
                "target_branch": "main",
                "resolutions": resolutions,
                "message": "Explicitly resolve ORM conflict",
            },
        )
        self.assertEqual(res_me.status_code, 200)
        self.assertTrue(res_me.json()["result"]["merged"])

        # Rollback preview and execute
        res_rbp = self.client.post(
            "/api/rollback/preview",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"target_commit_id": self.commits["c1"]},
        )
        self.assertEqual(res_rbp.status_code, 200)

        res_rbe = self.client.post(
            "/api/rollback/execute",
            params={"db_path": self.db_path, "session_id": "api-sess"},
            json={"target_commit_id": self.commits["c1"]},
        )
        self.assertEqual(res_rbe.status_code, 200)
        self.assertEqual(res_rbe.json()["pointer"]["active_commit_id"], self.commits["c1"])


if __name__ == "__main__":
    unittest.main()
