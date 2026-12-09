"""Phase 4 tests: Four comparison strategies on equivalent datasets."""

import unittest

from benchmarks.datasets.generator import load_dataset
from benchmarks.strategies import (
    ConventionalSummarizationStrategy,
    FullHistoryStrategy,
    GitContextStrategy,
    TruncationStrategy,
)


class TestPhase4Strategies(unittest.TestCase):
    def test_all_four_strategies_run_on_small_dataset(self) -> None:
        ds = load_dataset("benchmarks/datasets/small.json")
        sid = ds.turns[0].session_id
        s_turns = [t for t in ds.turns if t.session_id == sid]

        strategies = [
            FullHistoryStrategy(),
            ConventionalSummarizationStrategy(),
            TruncationStrategy(),
            GitContextStrategy(),
        ]
        outputs = [
            s.evaluate_session(
                sid,
                s_turns,
                branch="main",
                truncation_budget_tokens=ds.config.truncation_budget_tokens,
            )
            for s in strategies
        ]
        for out in outputs:
            self.assertGreater(out.original_tokens, 0)
            self.assertGreater(out.active_context_tokens, 0)
            self.assertEqual(out.counting_method, "estimated")
            self.assertTrue(len(out.active_context_text) > 0)

        # GitContext-AI preserves anchors while reducing tokens vs Full History
        fh, _, _, gc = outputs
        self.assertGreater(gc.anchor_tokens, 0)
        self.assertLess(gc.active_context_tokens, fh.active_context_tokens)


if __name__ == "__main__":
    unittest.main()
