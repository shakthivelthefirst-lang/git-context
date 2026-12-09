"""Stage 6B API tests for DAG Explorer endpoints."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from tests.test_phase6_api import _seed_two_branch_repo


class Phase6DAGAPITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "test_dag_api.db")
        self.commits = _seed_two_branch_repo(self.db_path, session_id="dag-sess")
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_list_commits_and_get_detail(self) -> None:
        res = self.client.get(
            "/api/commits",
            params={"db_path": self.db_path, "session_id": "dag-sess"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(data["total_nodes"], 4)
        self.assertEqual(data["active_branch"], "main")
        self.assertGreaterEqual(len(data["edges"]), 3)

        # Detail for feature branch commit
        res_detail = self.client.get(
            f"/api/commits/{self.commits['c3']}",
            params={"db_path": self.db_path, "session_id": "dag-sess"},
        )
        self.assertEqual(res_detail.status_code, 200)
        detail = res_detail.json()
        self.assertEqual(detail["node"]["commit"]["commit_id"], self.commits["c3"])
        self.assertIn(self.commits["c1"], detail["ancestors"])


if __name__ == "__main__":
    unittest.main()
