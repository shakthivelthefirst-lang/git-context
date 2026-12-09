"""Stage 6B API security, validation, and integrity tests."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


class Phase6APIIntegrityTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "integrity.db")
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_settings_never_expose_api_keys(self) -> None:
        prev_groq = os.environ.get("GROQ_API_KEY")
        os.environ["GROQ_API_KEY"] = "gsk_super_secret_do_not_expose_12345"
        try:
            res = self.client.get("/api/settings", params={"db_path": self.db_path})
            self.assertEqual(res.status_code, 200)
            raw_text = res.text
            self.assertNotIn("gsk_super_secret_do_not_expose_12345", raw_text)
            self.assertTrue(res.json()["providers"]["groq_api_key_configured"])
            self.assertFalse(res.json()["security"]["api_keys_exposed"])
        finally:
            if prev_groq is None:
                os.environ.pop("GROQ_API_KEY", None)
            else:
                os.environ["GROQ_API_KEY"] = prev_groq

    def test_path_traversal_rejected_and_invalid_inputs_return_4xx(self) -> None:
        res_trav = self.client.get("/api/health", params={"db_path": "../../etc/passwd"})
        self.assertEqual(res_trav.status_code, 400)

        res_bad_branch = self.client.post(
            "/api/branches",
            params={"db_path": self.db_path},
            json={"branch_name": ""},
        )
        self.assertEqual(res_bad_branch.status_code, 422)

        res_bad_demo = self.client.post("/api/demo/run", json={"scenario_id": "nonexistent"})
        self.assertEqual(res_bad_demo.status_code, 400)


if __name__ == "__main__":
    unittest.main()
