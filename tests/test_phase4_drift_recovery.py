"""Phase 4 tests: Controlled context-drift and recovery scenarios."""

import unittest

from benchmarks.metrics import evaluate_drift_and_recovery


class TestPhase4DriftRecovery(unittest.TestCase):
    def test_controlled_drift_scenarios_pass(self) -> None:
        results = evaluate_drift_and_recovery()
        self.assertEqual(len(results), 4)
        for res in results:
            self.assertFalse(res.drift_after_recovery, msg=res.scenario_id)
            self.assertTrue(res.permanent_drift_eliminated, msg=res.scenario_id)


if __name__ == "__main__":
    unittest.main()
