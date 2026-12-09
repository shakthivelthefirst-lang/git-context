"""Phase 4 tests: End-to-end benchmark runner and CSV/JSON export."""

import tempfile
import unittest
from pathlib import Path

from backend.services.benchmark_service import load_benchmark_results
from benchmarks.runner import run_all_benchmarks


class TestPhase4BenchmarkRunner(unittest.TestCase):
    def test_runner_exports_csv_and_json_on_small_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            summary = run_all_benchmarks(
                output_dir=tmpdir,
                dataset_names=("small",),
                scalability_scales=(20,),
            )
            self.assertEqual(len(summary["strategy_comparison"]), 4)
            self.assertEqual(len(summary["drift_recovery"]), 4)
            self.assertEqual(len(summary["scalability"]), 1)
            self.assertTrue((Path(tmpdir) / "strategy_comparison.csv").is_file())
            self.assertTrue((Path(tmpdir) / "drift_recovery.csv").is_file())
            self.assertTrue((Path(tmpdir) / "scalability.csv").is_file())
            json_path = Path(tmpdir) / "benchmark_summary.json"
            self.assertTrue(json_path.is_file())
            loaded = load_benchmark_results()
            self.assertIn("available", loaded)


if __name__ == "__main__":
    unittest.main()
