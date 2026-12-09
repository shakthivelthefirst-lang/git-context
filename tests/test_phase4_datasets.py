"""Phase 4 tests: Deterministic synthetic benchmark datasets."""

import unittest

from benchmarks.datasets.generator import (
    generate_dataset,
    load_dataset,
    load_workload_configs,
)


class TestPhase4Datasets(unittest.TestCase):
    def test_workload_configs_and_deterministic_generation(self) -> None:
        configs = load_workload_configs()
        self.assertEqual(set(configs.keys()), {"small", "medium", "large"})

        ds1 = generate_dataset(configs["small"])
        ds2 = generate_dataset(configs["small"])
        self.assertEqual(ds1.to_dict(), ds2.to_dict())
        self.assertGreater(len(ds1.turns), 10)
        self.assertGreater(len(ds1.questions), 5)

        kinds = {t.turn_kind for t in ds1.turns}
        self.assertIn("instruction", kinds)
        self.assertIn("fact", kinds)
        self.assertIn("tool_noise", kinds)
        self.assertIn("correction", kinds)
        self.assertIn("contradiction", kinds)

    def test_persisted_datasets_load_cleanly(self) -> None:
        for name in ("small", "medium", "large"):
            ds = load_dataset(f"benchmarks/datasets/{name}.json")
            self.assertEqual(ds.config.name, name)
            self.assertGreater(len(ds.turns), 0)


if __name__ == "__main__":
    unittest.main()
