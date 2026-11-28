"""Build a self-contained HTML animation of representative failure cases.

Usage (from personal_project/):
    python src/build_demo.py          # version 1 -> demo/failure_cases.html
    python src/build_demo.py --v2     # version 2 -> demo/failure_cases_v2.html
Needs results/main.csv, results/failures.csv, results/detours.csv.
Writes demo/failure_cases.html (open it in any browser, no server needed).

Cases are chosen by fixed rules from the result files (see pick_cases), then
re-simulated; the page only replays recorded paths.
"""
import csv
import json
import math
import os
import sys

import mapgen
import sim
from algo_apf import APF
from algo_bug2 import Bug2
from algo_dwa import DWA
from algo_dwa2 import DWA2
from analyze_failures import EXTENDED_STEPS, mirrored

HERE = os.path.dirname(__file__)
RESULTS = os.path.join(HERE, "..", "results")
OUT = os.path.join(HERE, "..", "demo", "failure_cases.html")
TEMPLATE = os.path.join(HERE, "demo_template.html")
STRIDE = 4  # keep every 4th simulation step
DWA_CLASS = DWA  # replaced by DWA2 with --v2


def read(name):
    with open(os.path.join(RESULTS, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pick_cases():
    main = {(r["kind"], int(r["seed"]), r["algo"]): r for r in read("main.csv")}
    fails = sorted(read("failures.csv"), key=lambda r: (r["kind"], int(r["seed"])))
    detours = read("detours.csv")

    def arrived(kind, seed, algo):
        return main[(kind, seed, algo)]["outcome"] == "arrived"

    def first(algo, kind, cond):
        for r in fails:
            if r["algo"] == algo and r["kind"] == kind and cond(r, int(r["seed"])):
                return int(r["seed"]), r
        return None

    cases = []

    def add(cid, title, algo, kind, found, text, mirror=False, extended=False):
        if found:
            seed, row = found
            cases.append({"id": cid, "title": title, "focus": algo, "kind": kind,
                          "seed": seed, "text": text(row), "mirror": mirror,
                          "extended": extended})
        else:
            print(f"no map matches case {cid}; skipped")

    add("apf-corridor", "APF: 벽 앞에서 멈춤", "APF", "corridor",
        first("APF", "corridor", lambda r, s: r["category"] == "stall"
              and arrived("corridor", s, "Bug2")),
        lambda r: "목표가 당기는 힘(파랑)과 장애물이 미는 힘(빨강)이 거의 상쇄되는 지점에서 "
                  f"APF가 더 나아가지 못한다. 마지막 1000스텝의 이동 범위는 {r['span']}이다. "
                  "같은 지도에서 Bug2는 도착한다.")
    add("apf-cluttered", "APF: 장애물 사이에서 멈춤", "APF", "cluttered",
        first("APF", "cluttered", lambda r, s: r["category"] == "stall"
              and arrived("cluttered", s, "DWA")),
        lambda r: "여러 장애물의 반발력이 합쳐져 목표 방향 힘을 상쇄한다. "
                  f"마지막 1000스텝의 이동 범위는 {r['span']}이다. 같은 지도에서 DWA는 도착한다.")
    add("bug2-slow", "Bug2: 시간이 모자람", "Bug2", "corridor",
        first("Bug2", "corridor", lambda r, s: r["category"] == "exploring"
              and r["ext_outcome"] == "arrived"),
        lambda r: "벽을 따라 새 길을 계속 가던 중에 제한 3000스텝이 끝난다. 이 화면의 Bug2는 제한을 "
                  f"4배로 늘려 재생한 것(진단용)으로 {r['ext_steps']}스텝에 도착한다. 본실험 결과는 타임아웃이다.",
        extended=True)
    add("bug2-side", "Bug2: 도는 방향 때문에 실패", "Bug2", "corridor",
        first("Bug2", "corridor", lambda r, s: r["mirror_outcome"] == "arrived"),
        lambda r: "항상 장애물을 왼쪽에 두고 도는 규칙 때문에 먼 길로 들어서 제한 스텝 안에 "
                  "도착하지 못한다. 점선은 같은 지도를 좌우 대칭해 반대쪽으로 돌게 한 실행(진단용)으로, "
                  f"도착한다 (이동 거리 {r['mirror_distance']}, 원래 실행 {r['distance']}).",
        mirror=True)
    add("bug2-both", "Bug2: 어느 쪽으로 돌아도 실패", "Bug2", "cluttered",
        first("Bug2", "cluttered", lambda r, s: r["mirror_outcome"] == "timeout"
              and r["ext_outcome"] == "timeout" and arrived("cluttered", s, "DWA")),
        lambda r: "스텝 제한을 4배로 늘려도, 점선처럼 반대쪽으로 돌아도 도착하지 못한다. "
                  "도는 방향이나 시간 부족만으로는 설명되지 않는 실패다. 같은 지도에서 DWA는 도착한다.",
        mirror=True)
    add("dwa-corridor", "DWA: 벽 앞에서 맴돎", "DWA", "corridor",
        first("DWA", "corridor", lambda r, s: r["category"] == "small_loop"
              and arrived("corridor", s, "Bug2")),
        lambda r: "예측 경로 점수만으로 움직여 벽 뒤의 틈으로 가는 우회를 고르지 못하고 같은 구역을 "
                  f"반복한다. 마지막 1000스텝 범위 {r['span']}, 재방문 비율 {r['revisit']}. "
                  "같은 지도에서 Bug2는 도착한다.")

    add("dwa-stall", "DWA: 모든 후보가 충돌해 정지", "DWA", "cluttered",
        first("DWA", "cluttered", lambda r, s: r["category"] == "stall"
              and arrived("cluttered", s, "Bug2")),
        lambda r: "좁은 곳에서 속도 후보가 모두 충돌로 예측되면, 이 구현은 멈추고 목표 쪽으로만 돈다. "
                  f"마지막 1000스텝 중 {r['fallback_tail']}스텝이 이 대체 동작이다. 속도 후보에서 정지(v=0)를 "
                  "빼고 만든 대체 동작이라 구현 선택의 영향이 있다. 같은 지도에서 Bug2는 도착한다.")

    open_detours = [d for d in detours if d["kind"] == "open"
                    and d["mirror_outcome"] == "arrived"]
    if open_detours:
        d = max(open_detours,
                key=lambda d: float(d["ratio"]) - float(d["mirror_ratio"]))
        cases.append({
            "id": "bug2-detour", "title": "Bug2: 도착하지만 크게 돌아감",
            "focus": "Bug2", "kind": "open", "seed": int(d["seed"]), "mirror": True,
            "text": f"도착은 하지만 A* 기준의 {float(d['ratio']):.1f}배를 이동한다. 점선(반대쪽으로 "
                    f"돌기, 진단용)은 {float(d['mirror_ratio']):.1f}배다."})
    return cases


def apf_forces(pose, visible, algo):
    """Attraction and total repulsion exactly as algo_apf computes them."""
    x, y = pose
    gx, gy = mapgen.GOAL[0] - x, mapgen.GOAL[1] - y
    gd = math.hypot(gx, gy) or 1.0
    att = (gx / gd, gy / gd)
    rx = ry = 0.0
    for ox, oy, r in visible:
        dx, dy = x - ox, y - oy
        c = math.hypot(dx, dy) or 1e-9
        d = max(c - r - mapgen.ROBOT_RADIUS, 0.05)
        if d < algo.d0:
            mag = algo.k_rep * (1.0 / d - 1.0 / algo.d0) / (d * d)
            rx += mag * dx / c
            ry += mag * dy / c
    return [round(v, 3) for v in (att[0], att[1], rx, ry)]


def trace(algo, game_map, max_steps=sim.MAX_STEPS):
    res = sim.run(algo, game_map, max_steps=max_steps)
    idx = list(range(0, len(res.path), STRIDE))
    if idx[-1] != len(res.path) - 1:
        idx.append(len(res.path) - 1)
    return res, idx, [[round(res.path[i][0], 2), round(res.path[i][1], 2)] for i in idx]


def build_case(case):
    m = mapgen.generate(case["kind"], case["seed"])
    runs = {}
    for name, cls in (("APF", APF), ("Bug2", Bug2), ("DWA", DWA_CLASS)):
        longer = case.get("extended") and name == case["focus"]
        res, idx, pts = trace(cls(), m,
                              EXTENDED_STEPS if longer else sim.MAX_STEPS)
        runs[name] = {"outcome": res.outcome, "steps": res.steps,
                      "distance": round(res.distance, 1), "index": idx, "path": pts,
                      "extended": bool(longer)}
        if name == "APF" and case["focus"] == "APF":
            a = cls()
            runs[name]["forces"] = [
                apf_forces(p, sim.visible_obstacles((p[0], p[1], 0.0), m.obstacles), a)
                for p in (res.path[i] for i in idx)]
    ghost = None
    if case["mirror"]:
        res, idx, pts = trace(Bug2(), mirrored(m))
        ghost = {"outcome": res.outcome, "index": idx,
                 "path": [[y, x] for x, y in pts]}  # mirror back to this map
    return {**case, "obstacles": [[round(v, 2) for v in o] for o in m.obstacles],
            "runs": runs, "ghost": ghost}


def main():
    global RESULTS, OUT, DWA_CLASS
    if "--v2" in sys.argv[1:]:
        RESULTS = os.path.join(RESULTS, "v2")
        OUT = OUT.replace(".html", "_v2.html")
        DWA_CLASS = DWA2
    data = {"start": mapgen.START, "goal": mapgen.GOAL,
            "size": [mapgen.WIDTH, mapgen.HEIGHT], "radius": mapgen.ROBOT_RADIUS,
            "sense": sim.SENSE_RANGE, "cases": [build_case(c) for c in pick_cases()]}
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page.replace("/*DATA*/null", blob))
    for c in data["cases"]:
        print(c["id"], c["kind"], c["seed"],
              {n: r["outcome"] for n, r in c["runs"].items()},
              "mirrored=" + c["ghost"]["outcome"] if c["ghost"] else "")
    print(f"wrote {os.path.relpath(OUT)} ({os.path.getsize(OUT) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
