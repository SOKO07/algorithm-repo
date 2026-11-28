import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import mapgen
import sim
from algo_dwa import DWA
from algo_dwa2 import DWA2

# ring with 0.02 clearance: no moving candidate is collision-free
RING = [(50.0 + 2.52 * c, 50.0 + 2.52 * s, 1.5)
        for c, s in ((1, 0), (0.7, 0.7), (0, 1), (-0.7, 0.7),
                     (-1, 0), (-0.7, -0.7), (0, -1), (0.7, -0.7))]
TOWARD_GOAL = math.pi / 4  # heading toward the goal from (50, 50)


class DWA2Test(unittest.TestCase):
    def test_v1_freezes_when_facing_goal_and_blocked(self):
        a = DWA()
        a.reset(mapgen.START, mapgen.GOAL)
        v, w = a.step((50.0, 50.0, TOWARD_GOAL), RING)
        self.assertEqual(v, 0.0)
        self.assertAlmostEqual(w, 0.0, places=6)  # nothing will ever change

    def test_v2_keeps_turning(self):
        a = DWA2()
        a.reset(mapgen.START, mapgen.GOAL)
        v, w = a.step((50.0, 50.0, TOWARD_GOAL), RING)
        self.assertEqual(v, 0.0)
        self.assertEqual(w, sim.OMEGA_MAX)

    def test_same_as_v1_when_never_blocked(self):
        m = mapgen.Map("open", 0, [(50.0, 53.0, 6.0)])
        a, b = sim.run(DWA(), m), sim.run(DWA2(), m)
        self.assertEqual((a.outcome, a.steps, a.distance),
                         (b.outcome, b.steps, b.distance))


if __name__ == "__main__":
    unittest.main()
