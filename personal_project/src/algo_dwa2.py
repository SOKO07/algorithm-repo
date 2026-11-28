"""DWA version 2: fixes the "frozen in a tight spot" failure of algo_dwa.DWA.

Found in the version 1 main experiment: when every candidate collides, v1 stops
and turns toward the goal.  If the goal direction is blocked it ends up facing
the obstacle, omega goes to 0 and nothing ever changes again.

Two candidate fixes, compared on the TUNING maps only:
    "spin"     keep turning in place in one fixed direction until some
               candidate is collision-free again
    "shorten"  retry the search with shorter prediction horizons; spin only if
               even the shortest one has no collision-free candidate

algo_dwa.DWA is left unchanged so that the version 1 results stay reproducible.
"""
from algo_dwa import BETA, GAMMA, T_PRED, DWA
from sim import OMEGA_MAX

# Chosen on the tuning maps (see final_report.md).
FIX = "spin"
SHORT_HORIZONS = (0.8, 0.4, 0.1)


class DWA2(DWA):
    name = "dwa2"

    def __init__(self, beta=BETA, gamma=GAMMA, t_pred=T_PRED, fix=FIX):
        super().__init__(beta, gamma, t_pred)
        if fix not in ("spin", "shorten"):
            raise ValueError(fix)
        self.fix = fix
        self.shorter = ([DWA(beta, gamma, t) for t in SHORT_HORIZONS if t < t_pred]
                        if fix == "shorten" else [])

    def reset(self, start, goal):
        super().reset(start, goal)
        for d in self.shorter:
            d.reset(start, goal)

    def step(self, pose, visible):
        v, w = super().step(pose, visible)
        if v > 0.0:  # only the all-candidates-collide fallback returns v = 0
            return v, w
        for d in self.shorter:
            v, w = d.step(pose, visible)
            if v > 0.0:
                return v, w
        return 0.0, OMEGA_MAX
