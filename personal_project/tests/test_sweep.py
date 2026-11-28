import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import mapgen
import run_sweep


class SweepTest(unittest.TestCase):
    def test_sweep_seeds_are_disjoint_from_tuning_and_evaluation(self):
        sweep = set(run_sweep.SWEEP_SEEDS)
        self.assertFalse(sweep & set(mapgen.TUNE_SEEDS))
        self.assertFalse(sweep & set(mapgen.EVAL_SEEDS))

    def test_version2_seeds_are_unused_elsewhere(self):
        used = (set(mapgen.TUNE_SEEDS) | set(mapgen.EVAL_SEEDS)
                | set(run_sweep.SWEEP_SEEDS))
        self.assertFalse(used & set(mapgen.EVAL2_SEEDS))
        self.assertFalse((used | set(mapgen.EVAL2_SEEDS)) & set(run_sweep.SWEEP2_SEEDS))

    def test_yields_requested_number_of_solvable_maps(self):
        got = list(run_sweep.sweep_maps(20, 3))
        solvable = [m for _, m in got if m is not None]
        self.assertEqual(len(solvable), 3)
        self.assertTrue(all(len(m.obstacles) == 20 for m in solvable))


if __name__ == "__main__":
    unittest.main()
