"""Phase 4 tests: Token efficiency formula and no-double-counting."""

import unittest

from benchmarks.metrics import compute_token_efficiency
from benchmarks.strategies.base import StrategyOutput


class TestPhase4TokenMetrics(unittest.TestCase):
    def test_token_reduction_formula_and_compression_ratio(self) -> None:
        out = StrategyOutput(
            strategy_name="GitContext-AI",
            session_id="s1",
            branch="main",
            active_context_text="abc",
            original_tokens=400,
            active_context_tokens=100,
            anchor_tokens=30,
            summary_tokens=70,
            pruned_tokens=250,
            reconstruction_tokens=100,
            counting_method="estimated",
            assembly_latency_ms=1.5,
        )
        m = compute_token_efficiency("small", [out])
        self.assertEqual(m.token_reduction_pct, 75.0)
        self.assertEqual(m.compression_ratio, 4.0)
        self.assertEqual(m.counting_method, "estimated")


if __name__ == "__main__":
    unittest.main()
