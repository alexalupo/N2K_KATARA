"""Disclosure experiments (the project's contribution; nothing here is in the KATARA paper).

For each setting we report accuracy cost and disclosure, averaged over both tables
and seeds 1-10:
  pattern precision   quality of the validated pattern
  questions           pattern + annotation questions
  adversary accuracy  how often the adversary gets a row's sensitive value right
                      (inferred when possible, else most-common-value fallback), for the
                      mean worker / worst worker / platform; compare with the blind baseline
                      (always guess the most common value). recovery (inference only) is in the CSV.
Run:  python experiments.py        (writes results/disclosure_experiments.csv and .md)
"""
import csv
import itertools

from katara.config import Config
from katara.pipeline import run_all

SEEDS = range(1, 11)


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def run(cfg_kwargs):
    res = []
    for s in SEEDS:
        res += run_all(Config(seed=s, **cfg_kwargs))
    d = lambda who, k: mean(r["disclosure"][who][k] for r in res)
    return {
        "pattern_precision": mean(r["after_pr"][0] for r in res),
        "pattern_q": mean(r["pattern_q"] for r in res),
        "fact_q": mean(r["fact_q"] for r in res),
        "cells_worker_mean": d("worker_mean", "cells_frac"),
        "recovery_worker_mean": d("worker_mean", "recovery"),
        "recovery_worker_worst": d("worker_worst", "recovery"),
        "recovery_platform": d("platform", "recovery"),
        "combined_worker_mean": d("worker_mean", "combined"),
        "combined_worker_worst": d("worker_worst", "combined"),
        "combined_platform": d("platform", "combined"),
        "sens_seen_platform": d("platform", "sens_frac"),
        "blind": mean(r["disclosure"]["blind"] for r in res),
    }


rows, md = [], []
def out(s=""):
    print(s); md.append(s)

out("# Disclosure experiments\n")
out("## A. Question design: how much context and how many tuples are shown (no accuracy penalty assumed)")
out("| context | kt | q | pattern precision | pattern Q | annotation Q | adversary acc.: mean worker | worst worker | platform | blind guess |")
out("|---|---|---|---|---|---|---|---|---|---|")
for mode, kt, q in itertools.product(("all", "minimal"), (1, 3, 5), (1, 3, 5)):
    r = run({"context_mode": mode, "kt": kt, "q": q})
    rows.append({"context": mode, "kt": kt, "q": q, **r})
    out("| %s | %d | %d | %.3f | %.1f | %.1f | %.3f | %.3f | %.3f | %.3f |" % (
        mode, kt, q, r["pattern_precision"], r["pattern_q"], r["fact_q"],
        r["combined_worker_mean"], r["combined_worker_worst"], r["combined_platform"], r["blind"]))

out("\n## B. Hypothetical accuracy cost of removing context (ASSUMPTION, not measured)")
out("Workers shown only the asked columns might answer less accurately. The penalty is subtracted from per-worker accuracy on pattern questions only; the values are illustrative, not estimates.")
out("| penalty | q | pattern precision (minimal context) | pattern precision (all context) |")
out("|---|---|---|---|")
for pen, q in itertools.product((0.0, 0.15, 0.30), (1, 3, 5)):
    a = run({"context_mode": "minimal", "q": q, "context_penalty": pen})
    b = run({"context_mode": "all", "q": q})
    out("| %.2f | %d | %.3f | %.3f |" % (pen, q, a["pattern_precision"], b["pattern_precision"]))

out("\n## C. Pool size (how widely questions are spread)")
out("| pool size | adversary acc.: mean worker | worst worker | platform |")
out("|---|---|---|---|")
for pool in (5, 20, 80):
    r = run({"pool_size": pool})
    out("| %d | %.3f | %.3f | %.3f |" % (pool, r["combined_worker_mean"], r["combined_worker_worst"], r["combined_platform"]))

with open("results/disclosure_experiments.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
open("results/disclosure_experiments.md", "w").write("\n".join(md) + "\n")
