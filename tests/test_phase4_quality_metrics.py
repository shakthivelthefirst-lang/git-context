"""Phase 4 tests: Deterministic answer-quality metrics."""

import unittest

from benchmarks.datasets.generator import EvaluationQuestion
from benchmarks.metrics import evaluate_answer_quality
from benchmarks.strategies.base import StrategyOutput


class TestPhase4QualityMetrics(unittest.TestCase):
    def test_quality_metrics_calculation(self) -> None:
        out = StrategyOutput(
            strategy_name="GitContext-AI",
            session_id="s1",
            branch="main",
            active_context_text="RULE_1 FACT_1 CORR_1 Always use CONTRA_1 Never use CONTRA_1",
            original_tokens=200,
            active_context_tokens=50,
            anchor_tokens=20,
            summary_tokens=30,
            pruned_tokens=150,
            reconstruction_tokens=50,
            counting_method="estimated",
            assembly_latency_ms=1.0,
            conflicts_detected=1,
        )
        questions = [
            EvaluationQuestion("q1", "s1", "instruction", "main", "sec", ["RULE_1"]),
            EvaluationQuestion("q2", "s1", "fact", "main", "db", ["FACT_1"]),
            EvaluationQuestion("q3", "s1", "correction", "main", "db", ["CORR_1"]),
            EvaluationQuestion("q4", "s1", "contradiction", "main", "db", ["CONTRA_1"]),
            EvaluationQuestion("q5", "s1", "fact", "main", "api", ["MISSING_FACT"]),
        ]
        qm = evaluate_answer_quality("GitContext-AI", "small", {("s1", "main"): out}, questions)
        self.assertEqual(qm.total_questions, 5)
        self.assertEqual(qm.exact_match_accuracy, 80.0)
        self.assertEqual(qm.instruction_retention_rate, 100.0)
        self.assertEqual(qm.contradiction_handling_accuracy, 100.0)
        self.assertEqual(qm.missing_context_rate, 20.0)


if __name__ == "__main__":
    unittest.main()
