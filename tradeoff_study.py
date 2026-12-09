"""Privacy-utility tradeoff study for the disclosure controls (project work; not in the KATARA paper).

For each sensitive-column setup (A, B, C) and each configuration of controls we run 30 seeds
over both synthetic tables and report:
  leakage      adversary accuracy minus blind-guess accuracy (0 = learns nothing from the questions)
               for the platform (all questions pooled) and for the worst single worker
  utility      error-detection recall / F1, pattern precision, number of questions
Values are means over seeds with 95% confidence intervals (1.96 * sd / sqrt(n)).
A configuration is on the Pareto frontier if no other configuration has both lower platform
leakage and higher detection recall.

Run:  python tradeoff_study.py     -> results/tradeoff.{md,csv}, results/tradeoff_platform.png, results/tradeoff_worker.png
"""
import csv
import math
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from katara.config import Config
from katara.pipeline import run_all

SEEDS = range(1, 31)
SETUPS = {"A": "last column sensitive", "B": "column 1 sensitive", "C": "last two columns sensitive"}
H = lambda n: {"assignment": "balanced", "worker_budget": n, "budget_mode": "hard"}
MASK = {"context_mode": "mask_sensitive"}
SKP, SKA = {"pattern_policy": "skip_sensitive"}, {"annotation_policy": "skip_sensitive"}

# (label, family, config)
CONFIGS = [
    ("plain KATARA", "baseline", {}),
    ("mask context", "context", MASK),
    ("minimal context", "context", {"context_mode": "minimal"}),
    ("skip annotation", "policy", SKA),
    ("mask + skip pattern", "policy", {**MASK, **SKP}),
    ("mask + skip annotation", "policy", {**MASK, **SKA}),
    ("mask + skip both", "policy", {**MASK, **SKP, **SKA}),
    ("minimal + skip annotation", "policy", {"context_mode": "minimal", **SKA}),
    ("balanced only", "budget", {"assignment": "balanced"}),
    ("hard budget 20", "budget", H(20)),
    ("hard budget 10", "budget", H(10)),
    ("hard budget 5", "budget", H(5)),
    ("mask + hard 10", "combined", {**MASK, **H(10)}),
    ("mask + skip pattern + hard 10", "combined", {**MASK, **SKP, **H(10)}),
    ("mask + skip pattern + hard 5", "combined", {**MASK, **SKP, **H(5)}),
]
COLORS = {"baseline": "black", "context": "tab:blue", "policy": "tab:green", "budget": "tab:purple", "combined": "tab:red"}


def ci(xs):
    return 1.96 * st.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else 0.0


def evaluate(setup, kw):
    per = {k: [] for k in ("leak_platform", "leak_worst", "leak_mean", "recall", "f1", "pattern", "questions", "sens_seen")}
    for s in SEEDS:
        res = run_all(Config(seed=s, sensitive_setup=setup, **kw))
        m = lambda f: sum(f(r) for r in res) / len(res)
        per["leak_platform"].append(m(lambda r: r["disclosure"]["platform"]["combined"] - r["disclosure"]["blind"]))
        per["leak_worst"].append(m(lambda r: r["disclosure"]["worker_worst"]["combined"] - r["disclosure"]["blind"]))
        per["leak_mean"].append(m(lambda r: r["disclosure"]["worker_mean"]["combined"] - r["disclosure"]["blind"]))
        per["recall"].append(m(lambda r: r["detection"][1]))
        per["f1"].append(m(lambda r: r["detection"][2]))
        per["pattern"].append(m(lambda r: r["after_pr"][0]))
        per["questions"].append(m(lambda r: r["pattern_q"] + r["fact_q"]))
        per["sens_seen"].append(m(lambda r: r["disclosure"]["platform"]["sens_frac"]))
    return {k: (st.mean(v), ci(v)) for k, v in per.items()}


def pareto(points):
    """Indices not dominated: nobody has leakage <= and recall >= with one strict."""
    keep = []
    for i, (lx, ry) in enumerate(points):
        dom = any((lx2 <= lx and ry2 >= ry) and (lx2 < lx or ry2 > ry) for j, (lx2, ry2) in enumerate(points) if j != i)
        if not dom:
            keep.append(i)
    return keep


data = {}
for setup in SETUPS:
    data[setup] = [evaluate(setup, kw) for _, _, kw in CONFIGS]
    print("done setup", setup, flush=True)

# ---------------- markdown + csv ----------------
md = ["# Privacy-utility tradeoff study\n",
      "30 seeds x 2 synthetic tables per cell, 20 workers, 3 per question. Leakage = adversary accuracy minus blind-guess accuracy; "
      "values are means with 95% CI. 'Pareto' marks configurations no other configuration beats on both platform leakage and detection recall.\n",
      "Sensitive-column setups: " + "; ".join(f"**{k}** = {v}" for k, v in SETUPS.items()) + ".\n"]
rows = []
for setup, desc in SETUPS.items():
    pts = [(d["leak_platform"][0], d["recall"][0]) for d in data[setup]]
    front = set(pareto(pts))
    md.append(f"\n## Setup {setup}: {desc}\n")
    md.append("| # | configuration | platform leakage | worst-worker leakage | detection recall | detection F1 | pattern precision | questions | Pareto |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for i, ((label, fam, kw), d) in enumerate(zip(CONFIGS, data[setup]), 1):
        md.append("| %d | %s | %.3f ± %.3f | %.3f ± %.3f | %.3f ± %.3f | %.3f | %.3f | %.1f | %s |" % (
            i, label, *d["leak_platform"], *d["leak_worst"], *d["recall"], d["f1"][0], d["pattern"][0], d["questions"][0], "yes" if i - 1 in front else ""))
        rows.append({"setup": setup, "config": label, "family": fam,
                     **{f"{k}_mean": v[0] for k, v in d.items()}, **{f"{k}_ci": v[1] for k, v in d.items()}, "pareto": i - 1 in front})

# robustness summary: same configuration across the three setups
md.append("\n## Do the conclusions hold across sensitive-column choices?\n")
md.append("Platform leakage / detection recall for key configurations (means over 30 seeds).\n")
md.append("| configuration | " + " | ".join(f"setup {k}" for k in SETUPS) + " |")
md.append("|---|" + "---|" * len(SETUPS))
for i, (label, _, _) in enumerate(CONFIGS):
    md.append(f"| {label} | " + " | ".join("%.3f / %.3f" % (data[k][i]["leak_platform"][0], data[k][i]["recall"][0]) for k in SETUPS) + " |")
open("results/tradeoff.md", "w").write("\n".join(md) + "\n")
with open("results/tradeoff.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# ---------------- figures ----------------
def figure(leak_key, title, path):
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.6), sharey=True)
    for ax, (setup, desc) in zip(axes, SETUPS.items()):
        pts = [(d[leak_key][0], d["recall"][0]) for d in data[setup]]
        front = sorted(pareto(pts), key=lambda i: pts[i][0])
        ax.step([pts[i][0] for i in front], [pts[i][1] for i in front], where="post", color="gray", lw=1, ls="--", zorder=1)
        for i, ((label, fam, _), d) in enumerate(zip(CONFIGS, data[setup]), 1):
            x, y = d[leak_key]
            ax.errorbar(x, d["recall"][0], xerr=d[leak_key][1], yerr=d["recall"][1], fmt="o", color=COLORS[fam],
                        ms=7, capsize=2, lw=1, zorder=3)
            offsets = [(7, 6), (7, -13), (-14, 6), (-14, -13)]       # spread labels so overlapping points stay readable
            ax.annotate(str(i), (x, d["recall"][0]), textcoords="offset points", xytext=offsets[i % 4], fontsize=9)
        ax.set_title(f"Setup {setup}: {desc}", fontsize=11)
        ax.set_xlabel("leakage (adversary accuracy minus blind guess)")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("error-detection recall (utility)")
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, label=f) for f, c in COLORS.items()]
    fig.legend(handles=handles, loc="upper right", fontsize=9, ncol=5, bbox_to_anchor=(0.99, 0.965), frameon=False)
    fig.suptitle(title + "  (dashed = Pareto frontier; bars = 95% CI over 30 seeds)", fontsize=12, x=0.01, ha="left")
    key = "\n".join("  ".join(f"{i}: {CONFIGS[i - 1][0]}" for i in range(a, min(a + 5, len(CONFIGS) + 1))) for a in (1, 6, 11))
    fig.text(0.5, -0.01, key, ha="center", va="top", fontsize=8, family="monospace")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)

figure("leak_platform", "Platform-level adversary (all questions pooled)", "results/tradeoff_platform.png")
figure("leak_worst", "Worst single worker", "results/tradeoff_worker.png")
print("\n".join(md[:30]))
