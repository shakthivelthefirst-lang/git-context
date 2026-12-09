"""Stage 6B API tests for Memory Inspector and historical reconstruction endpoints."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from tests.test_phase6_api import _seed_two_branch_repo


class Phase6MemoryAPITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "test_mem_api.db")
        self.commits = _seed_two_branch_repo(self.db_path, session_id="mem-sess")
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_memory_snapshot_and_reconstruct(self) -> None:
        res = self.client.get(
            "/api/memory",
            params={"db_path": self.db_path, "session_id": "mem-sess"},
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreaterEqual(len(data["anchors"]), 1)
        self.assertGreaterEqual(len(data["decisions"]), 1)

        res_rec = self.client.get(
            "/api/memory/reconstruct",
            params={
                "db_path": self.db_path,
                "session_id": "mem-sess",
                "commit_id": self.commits["c1"],
            },
        )
        self.assertEqual(res_rec.status_code, 200)
        rec = res_rec.json()
        self.assertEqual(rec["commit"]["commit_id"], self.commits["c1"])
        self.assertGreaterEqual(rec["total_active_tokens"], 1)


if __name__ == "__main__":
    unittest.main()
