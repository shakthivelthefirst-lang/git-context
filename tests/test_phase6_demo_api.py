"""Stage 6B API tests for Demo Center isolated database and deterministic scenarios."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


class Phase6DemoAPITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.demo_db = str(Path(self._tmp.name) / "isolated_demo.db")
        self._prev_env = os.environ.get("GITCONTEXT_DEMO_DB_PATH")
        os.environ["GITCONTEXT_DEMO_DB_PATH"] = self.demo_db
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        if self._prev_env is None:
            os.environ.pop("GITCONTEXT_DEMO_DB_PATH", None)
        else:
            os.environ["GITCONTEXT_DEMO_DB_PATH"] = self._prev_env
        self._tmp.cleanup()

    def test_demo_status_run_scenarios_workflow_and_reset(self) -> None:
        res_status = self.client.get("/api/demo/status")
        self.assertEqual(res_status.status_code, 200)
        self.assertEqual(len(res_status.json()["scenarios"]), 6)

        for sid in (
            "scenario_1_compression",
            "scenario_2_anchors",
            "scenario_3_branching",
            "scenario_4_merge",
            "scenario_5_rollback",
        ):
            res = self.client.post("/api/demo/run", json={"scenario_id": sid})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["kind"], "scenario")
            self.assertGreaterEqual(res.json()["result"]["anchor_count"], 1)

        res_wf = self.client.post("/api/demo/run", json={"scenario_id": "agent_workflow"})
        self.assertEqual(res_wf.status_code, 200)
        self.assertEqual(res_wf.json()["kind"], "agent_workflow")
        self.assertEqual(len(res_wf.json()["stages"]), 5)

        res_reset = self.client.post("/api/demo/reset")
        self.assertEqual(res_reset.status_code, 200)
        self.assertFalse(Path(self.demo_db).exists())


if __name__ == "__main__":
    unittest.main()
