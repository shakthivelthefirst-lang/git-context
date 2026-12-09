"""Stage 6M feature parity verification across all 9 migrated sections."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


class Phase6MigrationParityTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.demo_db = str(Path(self._tmp.name) / "parity_demo.db")
        self._prev_demo = os.environ.get("GITCONTEXT_DEMO_DB_PATH")
        os.environ["GITCONTEXT_DEMO_DB_PATH"] = self.demo_db
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        if self._prev_demo is None:
            os.environ.pop("GITCONTEXT_DEMO_DB_PATH", None)
        else:
            os.environ["GITCONTEXT_DEMO_DB_PATH"] = self._prev_demo
        self._tmp.cleanup()

    def test_nine_section_parity_end_to_end(self) -> None:
        # 8. Demo Center populates isolated DB
        res_demo = self.client.post("/api/demo/run", json={"scenario_id": "scenario_3_branching"})
        self.assertEqual(res_demo.status_code, 200)
        session_id = res_demo.json()["result"]["session_id"]

        # 1. Overview
        res_ov = self.client.get("/api/overview", params={"db_path": self.demo_db, "session_id": session_id})
        self.assertEqual(res_ov.status_code, 200)
        self.assertGreaterEqual(res_ov.json()["total_commits"], 2)

        # 2. DAG Explorer
        res_dag = self.client.get("/api/commits", params={"db_path": self.demo_db, "session_id": session_id})
        self.assertEqual(res_dag.status_code, 200)
        self.assertGreaterEqual(len(res_dag.json()["nodes"]), 2)

        # 3. Memory Inspector
        res_mem = self.client.get("/api/memory", params={"db_path": self.demo_db, "session_id": session_id})
        self.assertEqual(res_mem.status_code, 200)
        self.assertGreaterEqual(len(res_mem.json()["anchors"]), 1)

        # 4. Branch Manager
        res_br = self.client.get("/api/branches", params={"db_path": self.demo_db, "session_id": session_id})
        self.assertEqual(res_br.status_code, 200)
        self.assertGreaterEqual(len(res_br.json()["branches"]), 2)

        # 5. Diff & Merge
        branches = [b["name"] for b in res_br.json()["branches"]]
        other = next(b for b in branches if b != "main")
        res_diff = self.client.get(
            "/api/diff/branches",
            params={"db_path": self.demo_db, "session_id": session_id, "branch_a": "main", "branch_b": other},
        )
        self.assertEqual(res_diff.status_code, 200)

        # 6. Benchmark Results
        res_bm = self.client.get("/api/benchmarks")
        self.assertEqual(res_bm.status_code, 200)
        self.assertTrue(res_bm.json()["available"])

        # 7. System Metrics
        res_sys = self.client.get("/api/metrics", params={"db_path": self.demo_db, "session_id": session_id})
        self.assertEqual(res_sys.status_code, 200)
        self.assertEqual(res_sys.json()["storage_backend"], "SQLiteStorageBackend")

        # 9. Settings / About
        res_set = self.client.get("/api/settings", params={"db_path": self.demo_db})
        self.assertEqual(res_set.status_code, 200)
        self.assertTrue(res_set.json()["security"]["secrets_redacted"])


if __name__ == "__main__":
    unittest.main()
