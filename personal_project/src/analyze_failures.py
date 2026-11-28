"""Why did runs fail?  Re-run every timeout of the main experiment and diagnose it.

Usage (from personal_project/):

    python src/analyze_failures.py          # reads results/main.csv
    python src/analyze_failures.py --v2     # reads results/v2/main.csv, DWA2

Writes results/failures.csv (one row per timeout), results/detours.csv (Bug2
runs that arrived but drove at least DETOUR_RATIO times the A* reference) and
results/failures.md (summary).  Nothing here changes an algorithm or parameter.

Movement category of a timed-out run, from its path:
    stall        last 1000 steps stay inside a box with diagonal < 3
    small_loop   mostly revisiting old cells, inside a box with diagonal < 30
    large_loop   mostly revisiting old cells, over a larger box
    exploring    still reaching new places when the step limit hit
"revisiting" = at least 80 % of the last 1500 steps lie in a 2x2 cell that was
already visited more than 300 steps earlier.

Diagnostics (hypothesis tests, not new algorithms):
    extended     same run with 4x the step limit (all APF/Bug2 failures, a
                 fixed random sample of DWA failures because DWA is slow)
    mirrored     Bug2 on the map mirrored across the start-goal diagonal, which
                 is exactly Bug2 with the opposite turning side
    fallback     DWA steps in the last 1000 where every candidate collided
"""
import csv
import math
import os
import random
import statistics
import sys
from collections import Counter
from multiprocessing import Pool

import mapgen
import sim
from algo_apf import APF
from algo_bug2 import Bug2
from algo_dwa import DWA
from algo_dwa2 import DWA2

HERE = os.path.dirname(__file__)
RESULTS = os.path.join(HERE, "..", "results")
ALGOS = {"APF": APF, "Bug2": Bug2, "DWA": DWA}
WORKERS = 4
EXTENDED_STEPS = 4 * sim.MAX_STEPS
DWA_EXTENDED_SAMPLE = 40
SAMPLE_SEED = 2026
DETOUR_RATIO = 2.0
CELL = 2.0


class _Counting:
    """Mixin that records on which steps the all-candidates-collide fallback ran."""

    def reset(self, start, goal):
        super().reset(start, goal)
        self.fallback = []

    def step(self, pose, visible):
        v, w = super().step(pose, visible)
        self.fallback.append(v == 0.0)  # only the fallback returns v = 0
        return v, w


class CountingDWA(_Counting, DWA):
    pass


class CountingDWA2(_Counting, DWA2):
    pass


def mirrored(game_map):
    """Mirror across the line y = x; start, goal, initial heading are unchanged."""
    return mapgen.Map(game_map.kind, game_map.seed,
                      [(y, x, r) for x, y, r in game_map.obstacles])


def classify(path):
    tail = path[-1000:]
    xs, ys = [p[0] for p in tail], [p[1] for p in tail]
    span = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
    recent_from = max(0, len(path) - 1500)
    first_seen, revisits = {}, 0
    for i, (x, y) in enumerate(path):
        cell = (int(x // CELL), int(y // CELL))
        seen = first_seen.setdefault(cell, i)
        if i >= recent_from and i - seen > 300:
            revisits += 1
    revisit = revisits / (len(path) - recent_from)
    if span < 3.0:
        cat = "stall"
    elif revisit >= 0.8:
        cat = "small_loop" if span < 30.0 else "large_loop"
    else:
        cat = "exploring"
    return cat, span, revisit


def diagnose(job):
    kind, seed, name, extended, v2 = job
    m = mapgen.generate(kind, seed)
    if name == "DWA":
        algo = CountingDWA2() if v2 else CountingDWA()
    else:
        algo = ALGOS[name]()
    res = sim.run(algo, m)
    cat, span, revisit = classify(res.path)
    goal_d = [math.dist(p, mapgen.GOAL) for p in res.path]
    row = {"kind": kind, "seed": seed, "algo": name, "rerun_outcome": res.outcome,
           "category": cat, "span": f"{span:.2f}", "revisit": f"{revisit:.2f}",
           "min_goal_dist": f"{min(goal_d):.1f}",
           "end_goal_dist": f"{goal_d[-1]:.1f}",
           "distance": f"{res.distance:.1f}",
           "ext_outcome": "", "ext_steps": "", "mirror_outcome": "",
           "mirror_distance": "", "fallback_tail": ""}
    if name == "DWA":
        row["fallback_tail"] = sum(algo.fallback[-1000:])
    if extended:
        cls = DWA2 if v2 and name == "DWA" else ALGOS[name]
        ext = sim.run(cls(), m, max_steps=EXTENDED_STEPS)
        row["ext_outcome"], row["ext_steps"] = ext.outcome, ext.steps
    if name == "Bug2":
        mir = sim.run(Bug2(), mirrored(m))
        row["mirror_outcome"] = mir.outcome
        row["mirror_distance"] = f"{mir.distance:.1f}"
    return row


def detour(job):
    kind, seed, distance, astar = job
    mir = sim.run(Bug2(), mirrored(mapgen.generate(kind, seed)))
    return {"kind": kind, "seed": seed, "ratio": f"{distance / astar:.3f}",
            "mirror_outcome": mir.outcome,
            "mirror_ratio": f"{mir.distance / astar:.3f}"}


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def summary(rows, detours):
    cats = ("stall", "small_loop", "large_loop", "exploring")
    kinds = mapgen.KINDS
    out = ["# 실패(타임아웃) 진단", "",
           f"타임아웃 {len(rows)}건. 다시 실행해 결과가 같은 것: "
           f"{sum(r['rerun_outcome'] == 'timeout' for r in rows)}건", "",
           "## 표 A. 움직임 분류", "",
           "| 알고리즘 | 지도 유형 | 타임아웃 | " + " | ".join(cats) + " |",
           "|---|---|---:|" + "---:|" * len(cats)]
    for a in ALGOS:
        for k in list(kinds) + ["전체"]:
            sel = [r for r in rows if r["algo"] == a and (k == "전체" or r["kind"] == k)]
            c = Counter(r["category"] for r in sel)
            out.append(f"| {a} | {k} | {len(sel)} | "
                       + " | ".join(str(c[x]) for x in cats) + " |")
    out += ["", f"## 표 B. 스텝 제한을 {EXTENDED_STEPS}로 늘리면", "",
            "| 알고리즘 | 다시 실행 | 도착 | 도착한 실행의 중앙 스텝 |", "|---|---:|---:|---:|"]
    for a in ALGOS:
        sel = [r for r in rows if r["algo"] == a and r["ext_outcome"]]
        ok = [int(r["ext_steps"]) for r in sel if r["ext_outcome"] == "arrived"]
        med = f"{statistics.median(ok):.0f}" if ok else "-"
        out.append(f"| {a} | {len(sel)} | {len(ok)} | {med} |")
    out += ["", "## 표 C. Bug2 실패를 반대쪽으로 돌면 (좌우 대칭 지도)", "",
            "| 지도 유형 | Bug2 타임아웃 | 반대쪽이면 도착 |", "|---|---:|---:|"]
    for k in list(kinds) + ["전체"]:
        sel = [r for r in rows if r["algo"] == "Bug2" and (k == "전체" or r["kind"] == k)]
        ok = sum(r["mirror_outcome"] == "arrived" for r in sel)
        out.append(f"| {k} | {len(sel)} | {ok} |")
    shorter = [r for r in detours if r["mirror_outcome"] == "arrived"
               and float(r["mirror_ratio"]) < DETOUR_RATIO]
    out += ["", f"## 표 D. Bug2가 A* 기준의 {DETOUR_RATIO:g}배 이상 돌아서 도착한 경우", "",
            "| 지도 수 | 반대쪽이면 기준의 2배 미만으로 도착 |", "|---:|---:|",
            f"| {len(detours)} | {len(shorter)} |",
            "", "## 표 E. DWA 타임아웃의 마지막 1000스텝 중 '모든 후보 충돌' 대체 동작", "",
            "| 분류 | 건수 | 대체 동작 스텝 중앙값 | 한 번이라도 쓴 건수 |", "|---|---:|---:|---:|"]
    for c in cats:
        v = [int(r["fallback_tail"]) for r in rows
             if r["algo"] == "DWA" and r["category"] == c]
        if v:
            out.append(f"| {c} | {len(v)} | {statistics.median(v):.0f} | "
                       f"{sum(x > 0 for x in v)} |")
    return "\n".join(out)


def main():
    v2 = "--v2" in sys.argv[1:]
    results = os.path.join(RESULTS, "v2") if v2 else RESULTS
    with open(os.path.join(results, "main.csv"), newline="", encoding="utf-8") as f:
        main_rows = list(csv.DictReader(f))
    failed = [(r["kind"], int(r["seed"]), r["algo"]) for r in main_rows
              if r["outcome"] == "timeout"]
    dwa = [x for x in failed if x[2] == "DWA"]
    sample = set(random.Random(SAMPLE_SEED).sample(
        dwa, min(DWA_EXTENDED_SAMPLE, len(dwa))))
    jobs = [(k, s, a, a != "DWA" or (k, s, a) in sample, v2) for k, s, a in failed]
    long_ways = [(r["kind"], int(r["seed"]), float(r["distance"]),
                  float(r["astar_len"])) for r in main_rows
                 if r["algo"] == "Bug2" and r["outcome"] == "arrived"
                 and float(r["distance"]) >= DETOUR_RATIO * float(r["astar_len"])]
    print(f"timeouts={len(jobs)} detours={len(long_ways)} workers={WORKERS}",
          flush=True)
    rows = []
    with Pool(WORKERS) as pool:
        for i, row in enumerate(pool.imap(diagnose, jobs, chunksize=2), 1):
            rows.append(row)
            if i % 50 == 0 or i == len(jobs):
                print(f"[{i}/{len(jobs)}]", flush=True)
        detours = pool.map(detour, long_ways)
    write_csv(os.path.join(results, "failures.csv"), rows)
    write_csv(os.path.join(results, "detours.csv"), detours)
    with open(os.path.join(results, "failures.md"), "w", encoding="utf-8") as f:
        f.write(summary(rows, detours) + "\n")
    print(f"wrote failures.csv, detours.csv, failures.md in {os.path.relpath(results)}")


if __name__ == "__main__":
    main()
