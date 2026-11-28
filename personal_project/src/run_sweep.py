"""Difficulty sweep: cluttered maps with increasing obstacle counts.

Usage (from personal_project/):

    python src/run_sweep.py --out results/sweep.csv           # version 1
    python src/run_sweep.py --v2 --out results/v2/sweep.csv   # fixed DWA, new seeds

For each level in LEVELS the first MAPS_PER_LEVEL solvable maps are taken from
SWEEP_SEEDS (disjoint from the tuning and evaluation seeds) and every algorithm
runs once on each.  Unsolvable seeds are recorded as "rejected".  Resumable and
single process, like run_experiment.py.
"""
import argparse
import sys
import time

import mapgen
import sim
from algo_dwa2 import DWA2
from run_experiment import ALGOS, algo_order, open_writer

KIND = "cluttered"
LEVELS = (20, 30, 40, 50, 60)      # number of obstacles
MAPS_PER_LEVEL = 40
SWEEP_SEEDS = range(2000, 3000)    # neither tuning (0~49) nor eval (1000~1299)
SWEEP2_SEEDS = range(4000, 5000)   # version 2
FIELDS = ["level", "kind", "seed", "algo", "outcome", "distance", "steps",
          "compute_time"]


def sweep_maps(level, count=MAPS_PER_LEVEL, seeds=SWEEP_SEEDS):
    """Yield (seed, Map or None) until `count` solvable maps were produced."""
    found = 0
    for seed in seeds:
        m = mapgen.generate(KIND, seed, level)
        yield seed, m
        found += m is not None
        if found == count:
            return
    raise RuntimeError(f"not enough solvable maps at level {level}")


def done_keys(path):
    """(level, seed, algo) triples already stored."""
    import csv
    import os
    if not os.path.exists(path):
        return set()
    with open(path, newline="", encoding="utf-8") as f:
        return {(int(r["level"]), int(r["seed"]), r["algo"])
                for r in csv.DictReader(f)}


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True)
    p.add_argument("--maps", type=int, default=MAPS_PER_LEVEL,
                   help="solvable maps per level (smaller values for smoke tests)")
    p.add_argument("--v2", action="store_true",
                   help="use DWA2 on the version 2 sweep seeds")
    args = p.parse_args()
    if args.v2:
        ALGOS["DWA"] = DWA2
    seeds = SWEEP2_SEEDS if args.v2 else SWEEP_SEEDS
    done = done_keys(args.out)
    f, w = open_writer(args.out, FIELDS)
    t0 = time.time()
    with f:
        for level in LEVELS:
            n = 0
            for seed, m in sweep_maps(level, args.maps, seeds):
                if m is None:
                    if (level, seed, "-") not in done:
                        w.writerow({"level": level, "kind": KIND, "seed": seed,
                                    "algo": "-", "outcome": "rejected"})
                        f.flush()
                    continue
                n += 1
                for name in algo_order(f"sweep{level}", seed):
                    if (level, seed, name) in done:
                        continue
                    res = sim.run(ALGOS[name](), m)
                    w.writerow({"level": level, "kind": KIND, "seed": seed,
                                "algo": name, "outcome": res.outcome,
                                "distance": f"{res.distance:.3f}",
                                "steps": res.steps,
                                "compute_time": f"{res.compute_time:.6f}"})
                    f.flush()
                print(f"[level {level}: {n}/{args.maps}] seed {seed}  "
                      f"elapsed {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
