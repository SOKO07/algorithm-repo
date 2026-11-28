"""Compare DWA v1 with the candidate fixes on the TUNING maps only.

Usage (from personal_project/):  python src/compare_dwa_fix.py

All three use the frozen v1 parameters.  Reported: arrivals, collisions,
timeouts and how many timeouts are the "stall" kind (see analyze_failures).
"""
from collections import Counter
from multiprocessing import Pool

import mapgen
import sim
from algo_dwa import DWA
from algo_dwa2 import DWA2
from analyze_failures import classify

WORKERS = 4
VARIANTS = ("v1", "spin", "shorten")


def run_one(job):
    variant, kind, seed = job
    m = mapgen.generate(kind, seed)
    if m is None:
        return variant, kind, None, None
    algo = DWA() if variant == "v1" else DWA2(fix=variant)
    res = sim.run(algo, m)
    cat = classify(res.path)[0] if res.outcome == "timeout" else ""
    return variant, kind, res.outcome, cat


def main():
    jobs = [(v, k, s) for v in VARIANTS for k in mapgen.KINDS
            for s in mapgen.TUNE_SEEDS]
    with Pool(WORKERS) as pool:
        results = pool.map(run_one, jobs, chunksize=2)
    for v in VARIANTS:
        sel = [r for r in results if r[0] == v and r[2] is not None]
        out = Counter(r[2] for r in sel)
        by_kind = {k: sum(r[1] == k and r[2] == "arrived" for r in sel)
                   for k in mapgen.KINDS}
        stalls = sum(r[3] == "stall" for r in sel)
        print(f"{v:8s} maps={len(sel)} arrived={out['arrived']} "
              f"collision={out['collision']} timeout={out['timeout']} "
              f"(stall={stalls}) arrived_by_kind={by_kind}")


if __name__ == "__main__":
    main()
