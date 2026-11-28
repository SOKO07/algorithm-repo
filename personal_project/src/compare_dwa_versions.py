"""Effect of the DWA fix, always comparing v1 and v2 on the SAME maps.

Usage (from personal_project/):

    python src/compare_dwa_versions.py             # on the version 2 eval maps
    python src/compare_dwa_versions.py --on-v1     # on the version 1 eval maps

The version 1 and version 2 main experiments use different maps, so their DWA
numbers cannot be subtracted.

Default: runs DWA v1 on every version 2 map and pairs it with the DWA v2 results
in results/v2/main.csv.  Writes results/v2/dwa_v1_vs_v2.csv and .md.

--on-v1: runs DWA v2 on every version 1 map and pairs it with the DWA v1 results
in results/main.csv.  Those are the maps on which the defect was found, so this
shows the effect on the original data but is not an independent check.  It also
compares Bug2 with DWA v2 there (APF and Bug2 did not change).  Writes
results/dwa_v2_on_v1_maps.csv and .md.

Compute time is not measured here.
"""
import csv
import os
import sys
from multiprocessing import Pool

import mapgen
import sim
import summarize
from algo_dwa import DWA
from algo_dwa2 import DWA2

HERE = os.path.dirname(__file__)
V1 = os.path.join(HERE, "..", "results")
V2 = os.path.join(V1, "v2")
WORKERS = 4


def run_v1(job):
    kind, seed, v2_outcome = job
    outcome = sim.run(DWA(), mapgen.generate(kind, seed)).outcome
    return {"kind": kind, "seed": seed, "v1_outcome": outcome,
            "v2_outcome": v2_outcome}


def run_v2(job):
    kind, seed, v1_outcome = job
    outcome = sim.run(DWA2(), mapgen.generate(kind, seed)).outcome
    return {"kind": kind, "seed": seed, "v1_outcome": v1_outcome,
            "v2_outcome": outcome}


def against_bug2(rows, main_rows):
    """Arrival of Bug2 vs DWA v2, paired by map."""
    bug = {(r["kind"], int(r["seed"])): r["outcome"] == "arrived"
           for r in main_rows if r["algo"] == "Bug2"}
    out = ["", "## Bug2 vs DWA v2 (같은 지도)", "",
           "| 지도 유형 | Bug2 도착률 | DWA v2 도착률 | Bug2만 도착 | DWA만 도착 | p (McNemar) |",
           "|---|---:|---:|---:|---:|---:|"]
    for kind in list(mapgen.KINDS) + ["전체"]:
        sel = [r for r in rows if kind == "전체" or r["kind"] == kind]
        a = [bug[(r["kind"], r["seed"])] for r in sel]
        b = [r["v2_outcome"] == "arrived" for r in sel]
        oa = sum(x and not y for x, y in zip(a, b))
        ob = sum(y and not x for x, y in zip(a, b))
        out.append(f"| {kind} | {100 * sum(a) / len(sel):.1f}% | "
                   f"{100 * sum(b) / len(sel):.1f}% | {oa} | {ob} | "
                   f"{summarize.fmt_p(summarize.mcnemar_exact(oa, ob))} |")
    return "\n".join(out)


def table(rows, seeds="3000~3299"):
    out = [f"# DWA v1 vs v2 (같은 지도, 평가 시드 {seeds})", "",
           "| 지도 유형 | 지도 수 | v1 도착률 | v2 도착률 | v2만 도착 | v1만 도착 | p (McNemar) |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for kind in list(mapgen.KINDS) + ["전체"]:
        sel = [r for r in rows if kind == "전체" or r["kind"] == kind]
        a = [r["v1_outcome"] == "arrived" for r in sel]
        b = [r["v2_outcome"] == "arrived" for r in sel]
        only2 = sum(y and not x for x, y in zip(a, b))
        only1 = sum(x and not y for x, y in zip(a, b))
        out.append(f"| {kind} | {len(sel)} | {100 * sum(a) / len(sel):.1f}% | "
                   f"{100 * sum(b) / len(sel):.1f}% | {only2} | {only1} | "
                   f"{summarize.fmt_p(summarize.mcnemar_exact(only2, only1))} |")
    return "\n".join(out)


def main():
    on_v1 = "--on-v1" in sys.argv[1:]
    source = os.path.join(V1 if on_v1 else V2, "main.csv")
    with open(source, newline="", encoding="utf-8") as f:
        main_rows = list(csv.DictReader(f))
    jobs = [(r["kind"], int(r["seed"]), r["outcome"])
            for r in main_rows if r["algo"] == "DWA"]
    print(f"maps={len(jobs)} workers={WORKERS}", flush=True)
    with Pool(WORKERS) as pool:
        rows = pool.map(run_v2 if on_v1 else run_v1, jobs, chunksize=4)
    stem = (os.path.join(V1, "dwa_v2_on_v1_maps") if on_v1
            else os.path.join(V2, "dwa_v1_vs_v2"))
    with open(stem + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    text = table(rows, "1000~1299" if on_v1 else "3000~3299")
    if on_v1:
        text += "\n" + against_bug2(rows, main_rows)
    with open(stem + ".md", "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(f"wrote {os.path.relpath(stem)}.csv and .md")


if __name__ == "__main__":
    main()
