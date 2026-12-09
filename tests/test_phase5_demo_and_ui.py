"""Phase 5 tests: Demo Center (5 scenarios), 5-Session Agent Workflow, Offline Mode & UI."""

import tempfile
import unittest
from pathlib import Path

from gitcontext.config import GitContextConfig
from gitcontext.engine import GitContextEngine
from gitcontext.storage import SQLiteStorageBackend
import json

from backend.services.benchmark_service import load_benchmark_results
from backend.services.demo_service import (
    reset_demo_database,
    run_demo_scenario,
    run_realistic_agent_workflow,
)
from backend.services.settings_service import build_key_safe_settings


class TestPhase5DemoAndUI(unittest.TestCase):
    def test_all_five_demo_scenarios_and_repeated_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            demo_db = Path(tmpdir) / "demo.db"
            for scenario_id in (
                "scenario_1_compression",
                "scenario_2_anchors",
                "scenario_3_branching",
                "scenario_4_merge",
                "scenario_5_rollback",
            ):
                reset_demo_database(demo_db)
                res = run_demo_scenario(scenario_id, demo_db)
                self.assertGreater(res.original_tokens, 0)
                self.assertGreater(res.active_tokens, 0)
                self.assertGreaterEqual(res.anchor_count, 1)

                # Verify repeatable execution after reset
                reset_demo_database(demo_db)
                res2 = run_demo_scenario(scenario_id, demo_db)
                self.assertEqual(res.original_tokens, res2.original_tokens)
                self.assertEqual(res.active_tokens, res2.active_tokens)

            # Verify scenario-specific invariants
            reset_demo_database(demo_db)
            s2 = run_demo_scenario("scenario_2_anchors", demo_db)
            self.assertTrue(s2.highlights["exact_wording_preserved"])
            self.assertEqual(s2.highlights["hash_mismatches"], [])

            reset_demo_database(demo_db)
            s4 = run_demo_scenario("scenario_4_merge", demo_db)
            self.assertTrue(s4.highlights["unresolved_blocked"])
            self.assertEqual(len(s4.highlights["merge_parents"]), 2)

            reset_demo_database(demo_db)
            s5 = run_demo_scenario("scenario_5_rollback", demo_db)
            self.assertTrue(s5.highlights["drift_present_before"])
            self.assertTrue(s5.highlights["drift_removed_after"])
            self.assertTrue(s5.highlights["newer_commit_preserved"])

    def test_five_session_realistic_agent_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            demo_db = Path(tmpdir) / "agent_wf.db"
            stages = run_realistic_agent_workflow(demo_db)
            self.assertEqual(len(stages), 5)
            self.assertIn("Argon2", stages[1].active_context)
            self.assertIn("Always use Python type hints", stages[4].active_context)
            self.assertNotIn("remove Argon2 hashing", stages[4].active_context)

    def test_settings_demo_and_benchmark_services_without_secret_leak(self) -> None:
        cfg = GitContextConfig(
            llm_provider="groq",
            llm_api_key="gsk_phase5_secret_must_never_appear",
            llm_model="openai/gpt-oss-20b",
        )
        engine = GitContextEngine(storage=SQLiteStorageBackend(":memory:"), config=cfg)
        try:
            settings = build_key_safe_settings(engine, ":memory:")
            self.assertNotIn("gsk_phase5_secret_must_never_appear", json.dumps(settings))
            self.assertTrue(settings["security"]["secrets_redacted"])
            bench = load_benchmark_results()
            self.assertTrue(bench["available"])
        finally:
            engine.close()


if __name__ == "__main__":
    unittest.main()
