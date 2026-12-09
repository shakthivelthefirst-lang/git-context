"""Stage 6M integration tests for React dist serving, CORS, and OpenAPI schema."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import FRONTEND_DIST, create_app


class Phase6FrontendIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "spa.db")
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self._tmp.cleanup()

    def test_spa_dist_and_openapi_and_cors(self) -> None:
        self.assertTrue((FRONTEND_DIST / "index.html").exists())

        res_root = self.client.get("/")
        self.assertEqual(res_root.status_code, 200)
        self.assertIn("GitContext-AI", res_root.text)

        # SPA client-side route fallback
        res_dag = self.client.get("/dag")
        self.assertEqual(res_dag.status_code, 200)
        self.assertIn('<div id="root"></div>', res_dag.text)

        # OpenAPI schema exposes all Phase 6 endpoints
        res_oa = self.client.get("/api/openapi.json")
        self.assertEqual(res_oa.status_code, 200)
        paths = res_oa.json()["paths"]
        for expected in (
            "/api/health",
            "/api/overview",
            "/api/commits",
            "/api/branches",
            "/api/memory",
            "/api/diff/commits",
            "/api/merge/preview",
            "/api/rollback/execute",
            "/api/benchmarks",
            "/api/metrics",
            "/api/demo/run",
            "/api/settings",
        ):
            self.assertIn(expected, paths)

        # CORS preflight from Vite dev origin
        res_cors = self.client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertEqual(res_cors.status_code, 200)
        self.assertEqual(
            res_cors.headers.get("access-control-allow-origin"),
            "http://localhost:5173",
        )


if __name__ == "__main__":
    unittest.main()
