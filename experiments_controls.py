"""Experiments for the three disclosure controls (project work; none of this is in the KATARA paper).

D. Worker assignment and budget      (limits what ONE worker sees)
E. Owner policies and context        (limits what ANY worker sees; costs accuracy/recall)
F. Disclosure-aware scheduler        (changes which variables are asked at all)
G. KB overlay                        (limits what leaks into the shared KB; costs reuse)

Adversary accuracy = how often the linkage adversary gets a row's sensitive value right
(inferred where possible, else most-common-value fallback); `blind` is the no-information
baseline, so leakage = adversary accuracy - blind. Averages are over both tables and seeds.
Run:  python experiments_controls.py     -> results/controls_experiments.{md,csv}
"""
import csv
import itertools

from katara.config import Config
from katara.pipeline import run_all, run_batches


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def collect(kwargs, seeds):
    res = []
    for s in seeds:
        res += run_all(Config(seed=s, **kwargs))
    return res


def summary(res):
    d = lambda who, k: mean(r["disclosure"][who][k] for r in res)
    return {
        "pattern_precision": mean(r["after_pr"][0] for r in res),
        "det_recall": mean(r["detection"][1] for r in res),
        "det_f1": mean(r["detection"][2] for r in res),
        "pattern_q": mean(r["pattern_q"] for r in res),
        "fact_q": mean(r["fact_q"] for r in res),
        "vars": mean(r["muvf_vars"] for r in res),
        "max_worker_sens": mean(r["max_worker_sens_cells"] for r in res),
        "violations": mean(r["budget_violations"] for r in res),
        "asked_sens_var": mean(1 if r["asked_sensitive_var"] else 0 for r in res),
        "acc_mean": d("worker_mean", "combined"),
        "acc_worst": d("worker_worst", "combined"),
        "acc_platform": d("platform", "combined"),
        "sens_platform": d("platform", "sens_frac"),
        "blind": mean(r["disclosure"]["blind"] for r in res),
    }


rows, md = [], []
def out(s=""):
    print(s); md.append(s)

S10, S30 = range(1, 11), range(1, 31)
out("# Experiments for the three disclosure controls\n")
out("Both synthetic tables, 100 rows, 20 workers, 3 workers per question. 'Adversary acc.' is the linkage adversary's accuracy on the sensitive column; blind guessing scores about 0.08.\n")

# ---------------- D ----------------
out("## D. Worker assignment and per-worker budget (seeds 1-10)")
out("Soft budget: exceed it if needed and count violations. Hard budget: never exceed it; what cannot be placed is not asked.\n")
out("| assignment | budget | max sensitive cells any worker sees | budget violations | questions | detection recall | adversary acc.: mean worker | worst worker | platform |")
out("|---|---|---|---|---|---|---|---|---|")
for name, kw in (("random", {}),
                 ("balanced", {"assignment": "balanced"}),
                 ("balanced + soft 10", {"assignment": "balanced", "worker_budget": 10, "budget_mode": "soft"}),
                 ("balanced + hard 20", {"assignment": "balanced", "worker_budget": 20, "budget_mode": "hard"}),
                 ("balanced + hard 10", {"assignment": "balanced", "worker_budget": 10, "budget_mode": "hard"}),
                 ("balanced + hard 5", {"assignment": "balanced", "worker_budget": 5, "budget_mode": "hard"})):
    r = summary(collect(kw, S10)); rows.append({"section": "D", "setting": name, **kw, **r})
    out("| %s | %s | %.1f | %.1f | %.1f | %.3f | %.3f | %.3f | %.3f |" % (
        name, kw.get("worker_budget", "none"), r["max_worker_sens"], r["violations"],
        r["pattern_q"] + r["fact_q"], r["det_recall"], r["acc_mean"], r["acc_worst"], r["acc_platform"]))
out("\nBalancing alone halves the most any worker sees. A soft budget below what the pool can carry (about 14 here) changes nothing, it only counts violations. A hard budget enforces the cap and also lowers the platform total, but the price is detection recall, because pieces that cannot be placed are never verified. Small differences in detection between random and balanced come from the changed random stream, not from the control.\n")

# ---------------- E ----------------
out("## E. Owner policies and context (seeds 1-10)")
out("Policies decide what is allowed to reach the crowd. 'pattern precision @0.15' repeats the run with an ASSUMED accuracy penalty of 0.15 when all context is hidden (scaled by the fraction hidden): illustrative, not measured.\n")
out("| context | pattern policy | annotation policy | pattern prec. | pattern prec. @0.15 | detection recall | detection F1 | questions | sensitive cells seen (platform) | adversary acc.: mean worker | worst | platform |")
out("|---|---|---|---|---|---|---|---|---|---|---|---|")
for ctx, pp, ap in itertools.product(("all", "mask_sensitive", "minimal"), ("validate_all", "skip_sensitive"), ("all", "skip_sensitive")):
    kw = {"context_mode": ctx, "pattern_policy": pp, "annotation_policy": ap}
    r = summary(collect(kw, S10))
    pen = summary(collect({**kw, "context_penalty": 0.15}, S10))["pattern_precision"]
    rows.append({"section": "E", **kw, **r, "pattern_precision_pen015": pen})
    out("| %s | %s | %s | %.3f | %.3f | %.3f | %.3f | %.1f | %.2f | %.3f | %.3f | %.3f |" % (
        ctx, pp, ap, r["pattern_precision"], pen, r["det_recall"], r["det_f1"],
        r["pattern_q"] + r["fact_q"], r["sens_platform"], r["acc_mean"], r["acc_worst"], r["acc_platform"]))

# ---------------- F ----------------
out("\n## F. Disclosure-aware scheduler (seeds 1-30)")
out("Ordering can only help when validating a low-disclosure variable makes a sensitive one unnecessary. Context is hidden so that variables differ in what they expose; lambda=1000 is an extreme setting to test whether ordering can matter at all.\n")
out("| context | top-k | scheduler | lambda | variables asked | sensitive variable asked | pattern precision | sensitive cells seen (platform) | adversary acc. (platform) |")
out("|---|---|---|---|---|---|---|---|---|")
for ctx, k, (sch, lam) in itertools.product(("mask_sensitive", "minimal"), (5, 20), (("muvf", 0), ("disclosure_aware", 3), ("disclosure_aware", 1000))):
    kw = {"context_mode": ctx, "max_patterns": k, "scheduler": sch, "disclosure_weight": lam}
    r = summary(collect(kw, S30)); rows.append({"section": "F", **kw, **r})
    out("| %s | %d | %s | %d | %.2f | %.2f | %.3f | %.3f | %.3f |" % (ctx, k, sch, lam, r["vars"], r["asked_sens_var"], r["pattern_precision"], r["sens_platform"], r["acc_platform"]))
out("\nResult: no effect on these tables. At top-k=5 the sensitive variable is pruned by coupling under either ordering; at top-k=20 nothing prunes it under either ordering. The scheduler works as designed (see tests/test_controls.py on a constructed case) but this data gives it nothing to improve, so it is implemented and unproven.")

# ---------------- G ----------------
out("\n## G. Where crowd-confirmed facts go: KB overlay (4 successive batches of the `players` source, seeds 1-10)")
out("| KB mode | annotation Q batch 1 | batch 2 | batch 3 | batch 4 | total | facts promoted to shared KB | of which from sensitive columns |")
out("|---|---|---|---|---|---|---|---|")
for mode in ("shared", "promote", "local"):
    per = [[] for _ in range(4)]
    prom = sens = 0
    for s in S10:
        res, sess = run_batches(Config(seed=s), "players", 4, mode)
        for b, r in enumerate(res):
            per[b].append(r["fact_q"])
        prom += sess.promoted; sens += sess.promoted_sensitive
    m = [mean(p) for p in per]
    rows.append({"section": "G", "kb_mode": mode, "batches": m, "promoted": prom / len(S10), "promoted_sensitive": sens / len(S10)})
    out("| %s | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f |" % (mode, *m, sum(m), prom / len(S10), sens / len(S10)))
out("\n'shared' is KATARA as published. 'local' discards what each job learns. 'promote' keeps reuse for non-sensitive facts only.")

with open("results/controls_experiments.csv", "w", newline="") as f:
    keys = sorted({k for r in rows for k in r})
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
open("results/controls_experiments.md", "w").write("\n".join(md) + "\n")
