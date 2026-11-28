"""Figures for the main experiment and the sweep (needs matplotlib).

Usage (from personal_project/):

    python src/plot_results.py          # version 1
    python src/plot_results.py --v2     # results/v2 -> figures/v2

Reads results/main.csv and results/sweep.csv, writes to figures/:
  fig_rates.png        arrival rate by map kind with 95% Wilson intervals
  fig_sweep.png        arrival rate vs obstacle count with 95% Wilson bands
  fig_cost.png         compute time per step by map kind (log scale)
  fig_path_ratio.png   path length / A* reference, maps where all three arrived

The numbers behind the figures are in results/summary.md and the CSV files.
"""
import csv
import os
import sys

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    sys.exit("matplotlib is required for plotting: pip install matplotlib")

import summarize
from plot_traj import COLORS, OUT

RESULTS = os.path.join(os.path.dirname(__file__), "..", "results")
ALGOS = summarize.ALGOS
KINDS = ("open", "cluttered", "corridor")
MARKERS = {"APF": "o", "Bug2": "s", "DWA": "^"}  # identity is not colour-only
INK, MUTED, GRID = "#222222", "#666666", "#e4e4e4"


def style(ax, ylabel):
    ax.set_ylabel(ylabel, color=INK)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=INK)


def rate(rows):
    n = len(rows)
    k = sum(r["outcome"] == "arrived" for r in rows)
    lo, hi = summarize.wilson(k, n)
    return 100 * k / n, 100 * lo, 100 * hi, n


def fig_rates(rows):
    groups = KINDS + ("all",)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    width = 0.26
    for j, a in enumerate(ALGOS):
        for i, g in enumerate(groups):
            sel = [r for r in rows if r["algo"] == a and (g == "all" or r["kind"] == g)]
            p, lo, hi, _ = rate(sel)
            x = i + (j - 1) * width
            ax.bar(x, p, width - 0.03, color=COLORS[a], label=a if i == 0 else None)
            ax.errorbar(x, p, yerr=[[p - lo], [hi - p]], color=INK, capsize=3,
                        linewidth=1)
            ax.text(x, hi + 1.5, f"{p:.0f}", ha="center", va="bottom",
                    fontsize=8, color=INK)
    counts = [len({(r['kind'], r['seed']) for r in rows
                   if g == "all" or r["kind"] == g}) for g in groups]
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([f"{g}\n({n} maps)" for g, n in zip(groups, counts)])
    ax.set_ylim(0, 112)
    style(ax, "arrival rate (%)")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.1))
    return fig


def fig_sweep(rows):
    levels = sorted({int(r["level"]) for r in rows})
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    for a in ALGOS:
        stats = [rate([r for r in rows if r["algo"] == a and int(r["level"]) == lv])
                 for lv in levels]
        p = [s[0] for s in stats]
        ax.fill_between(levels, [s[1] for s in stats], [s[2] for s in stats],
                        color=COLORS[a], alpha=0.12, linewidth=0)
        ax.plot(levels, p, color=COLORS[a], marker=MARKERS[a], markersize=8,
                linewidth=2, label=a)
        ax.text(levels[-1] + 1.2, p[-1], f"{a} {p[-1]:.0f}%", va="center",
                fontsize=9, color=INK)
    ax.set_xticks(levels)
    ax.set_xlim(levels[0] - 2, levels[-1] + 10)
    ax.set_ylim(0, 105)
    ax.set_xlabel("obstacles per cluttered map (40 maps per level)", color=INK)
    style(ax, "arrival rate (%)")
    ax.legend(frameon=False, loc="lower left")
    return fig


def fig_cost(rows):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    width = 0.26
    for j, a in enumerate(ALGOS):
        for i, k in enumerate(KINDS):
            sel = [r for r in rows if r["algo"] == a and r["kind"] == k]
            ms = (1000 * sum(float(r["compute_time"]) for r in sel)
                  / sum(int(r["steps"]) for r in sel))
            x = i + (j - 1) * width
            ax.bar(x, ms, width - 0.03, color=COLORS[a], label=a if i == 0 else None)
            ax.text(x, ms * 1.12, f"{ms:.3f}", ha="center", va="bottom",
                    fontsize=8, color=INK)
    ax.set_yscale("log")
    ax.set_ylim(0.001, 3)
    ax.set_xticks(range(len(KINDS)))
    ax.set_xticklabels(KINDS)
    style(ax, "compute time per step (ms, log scale)")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.1))
    return fig


def fig_path_ratio(rows):
    maps = summarize.by_map(rows)
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.4), sharey=True)
    for ax, k in zip(axes, KINDS):
        common = [m for (kind, _), m in maps.items() if kind == k
                  and all(a in m and m[a]["outcome"] == "arrived" for a in ALGOS)]
        data = [[float(m[a]["distance"]) / float(m[a]["astar_len"]) for m in common]
                for a in ALGOS]
        box = ax.boxplot(data, widths=0.55, patch_artist=True,
                         medianprops={"color": INK, "linewidth": 1.5},
                         flierprops={"marker": ".", "markersize": 4,
                                     "markeredgecolor": MUTED})
        for patch, a in zip(box["boxes"], ALGOS):
            patch.set_facecolor(COLORS[a])
            patch.set_alpha(0.75)
        ax.set_xticks(range(1, len(ALGOS) + 1))
        ax.set_xticklabels(ALGOS)
        ax.axhline(1.0, color=MUTED, linewidth=1, linestyle="--")
        ax.set_title(f"{k} ({len(common)} maps)", fontsize=10, color=INK)
        style(ax, "path length / A* reference" if ax is axes[0] else "")
    return fig


def load(name):
    path = os.path.join(RESULTS, name)
    with open(path, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["outcome"] != "rejected"]


def main():
    global RESULTS
    out = OUT
    if "--v2" in sys.argv[1:]:
        RESULTS = os.path.join(RESULTS, "v2")
        out = os.path.join(OUT, "v2")
    os.makedirs(out, exist_ok=True)
    main_rows, sweep_rows = load("main.csv"), load("sweep.csv")
    jobs = (("fig_rates.png", lambda: fig_rates(main_rows)),
            ("fig_sweep.png", lambda: fig_sweep(sweep_rows)),
            ("fig_cost.png", lambda: fig_cost(main_rows)),
            ("fig_path_ratio.png", lambda: fig_path_ratio(main_rows)))
    for name, make in jobs:
        fig = make()
        fig.tight_layout()
        fig.savefig(os.path.join(out, name), dpi=140)
        plt.close(fig)
        print(name)


if __name__ == "__main__":
    main()
