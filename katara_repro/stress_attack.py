"""Stress test of the disclosure controls against stronger adversaries (project work).

Adversaries (see katara/attacks.py):  L0 weak linkage | L1 deep linkage | K0 KB-only | K1 inference-aware
Two models of what the adversary's public KB contains:
  full   the KB contains 80% of ALL facts, including the sensitive ones (the sensitive attribute is
         partly public; K0 shows how much)
  priv   the table is about PRIVATE individuals: facts whose subject is a table identity are removed,
         general world knowledge (city -> country) remains
Leakage is reported two ways:
  over blind   adversary accuracy minus blind-guess accuracy   (assumes nothing about public knowledge)
  over KB-only K1 - K0, the part attributable to the questions themselves
Collusion: groups of k workers pool their questions (k=1 single worker, k=20 = the whole platform).

Run:  python stress_attack.py      -> results/stress_attack.{md,csv}, results/stress_attack.png (about 6 minutes)
"""
import csv
import math
import random
import statistics as st


from katara import attacks
from katara.config import Config
from katara.pipeline import run_all

SEEDS = range(1, 21)
SETUPS = {"A": "last column sensitive", "B": "column 1 sensitive", "C": "last two columns sensitive"}
H = lambda n: {"assignment": "balanced", "worker_budget": n, "budget_mode": "hard"}
MASK = {"context_mode": "mask_sensitive"}
SKP, SKA = {"pattern_policy": "skip_sensitive"}, {"annotation_policy": "skip_sensitive"}
CONFIGS = [
    ("plain KATARA", {}),
    ("mask context", MASK),
    ("minimal context", {"context_mode": "minimal"}),
    ("mask + skip pattern", {**MASK, **SKP}),
    ("mask + skip annotation", {**MASK, **SKA}),
    ("mask + skip both", {**MASK, **SKP, **SKA}),
    ("hard budget 10", H(10)),
    ("mask + skip pattern + hard 10", {**MASK, **SKP, **H(10)}),
    ("minimal + skip annotation", {"context_mode": "minimal", **SKA}),
    ("minimal + skip both", {"context_mode": "minimal", **SKP, **SKA}),
]
KS = (1, 5, 20)
COLLUSION_SHOWN = ["plain KATARA", "mask + skip pattern", "mask + skip both", "minimal + skip both"]


def ci(xs):
    return 1.96 * st.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else 0.0


def one_run(setup, kw, seed):
    res = run_all(Config(seed=seed, sensitive_setup=setup, **kw))
    rng = random.Random(seed)
    acc = {}
    def add(k, v): acc.setdefault(k, []).append(v)
    for r in res:
        t, log, pool = r["_table"], r["question_log"], r["_pool_size"]
        pub_full, pat = r["_public_kb"], t.truth_pattern
        pub_priv = attacks.public_only_kb(pub_full, t)
        add("blind", r["disclosure"]["blind"])
        add("recall", r["detection"][1])
        add("L0", r["disclosure"]["platform"]["combined"])
        add("L1", attacks.accuracy(t, log, "L1", rng=rng))
        add("K0_full", attacks.accuracy(t, [], "K0", pub_full, pat, rng))
        add("K0_priv", attacks.accuracy(t, [], "K0", pub_priv, pat, rng))
        for k in KS:
            groups = attacks.collusion_groups(pool, k, 4 if k == 1 else 3, rng)
            for name, kb in (("full", pub_full), ("priv", pub_priv)):
                vals = [attacks.accuracy(t, attacks.entries_for(log, g), "K1", kb, pat, rng) for g in groups]
                add(f"K1_{name}_k{k}", sum(vals) / len(vals))
    return {k: sum(v) / len(v) for k, v in acc.items()}


data = {}
for setup in SETUPS:
    for label, kw in CONFIGS:
        runs = [one_run(setup, kw, s) for s in SEEDS]
        keys = runs[0].keys()
        data[(setup, label)] = {k: (st.mean(x[k] for x in runs), ci([x[k] for x in runs])) for k in keys}
        # derived quantities with CI computed per seed
        for name in ("full", "priv"):
            diffs = [x[f"K1_{name}_k20"] - x[f"K0_{name}"] for x in runs]
            data[(setup, label)][f"gain_{name}"] = (st.mean(diffs), ci(diffs))
            for k in KS:
                d = [x[f"K1_{name}_k{k}"] - x[f"K0_{name}"] for x in runs]
                data[(setup, label)][f"gain_{name}_k{k}"] = (st.mean(d), ci(d))
        data[(setup, label)]["over_blind_L0"] = (st.mean(x["L0"] - x["blind"] for x in runs), ci([x["L0"] - x["blind"] for x in runs]))
        data[(setup, label)]["over_blind_K1priv"] = (st.mean(x["K1_priv_k20"] - x["blind"] for x in runs), ci([x["K1_priv_k20"] - x["blind"] for x in runs]))
    print("done setup", setup, flush=True)

md = ["# Stress test against stronger adversaries\n",
      "20 seeds x 2 synthetic tables per cell; means with 95% CI over seeds. Platform view (all questions pooled) unless stated.\n",
      "Adversaries: **L0** weak linkage (what earlier results used) | **L1** deep linkage | **K0** KB-only (knows every identity, ignores the questions) | **K1** inference-aware (questions + KB along the schema). "
      "KB models: **full** = KB holds 80% of all facts, sensitive ones included | **priv** = facts about the table's individuals removed, general world knowledge kept.\n",
      "'Gain' = K1 minus K0 with the same KB: the part of the adversary's accuracy attributable to the questions. Blind-guess accuracy is the no-information floor.\n"]
rows = []
for setup, desc in SETUPS.items():
    md.append(f"\n## Setup {setup}: {desc}\n")
    d0 = data[(setup, CONFIGS[0][0])]
    md.append("Reference levels: blind %.3f | K0 full-KB %.3f | K0 private-KB %.3f\n" % (d0["blind"][0], d0["K0_full"][0], d0["K0_priv"][0]))
    md.append("| configuration | detection recall | L0 leak over blind | K1 (private KB) leak over blind | **gain over KB-only, private KB** | gain over KB-only, full KB | K1 private-KB gain: 1 worker | 5 colluding | 20 (platform) |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for label, _ in CONFIGS:
        d = data[(setup, label)]
        f = lambda key: "%.3f ± %.3f" % d[key]
        md.append(f"| {label} | {d['recall'][0]:.3f} | {f('over_blind_L0')} | {f('over_blind_K1priv')} | **{f('gain_priv')}** | {f('gain_full')} | "
                  f"{d['gain_priv_k1'][0]:.3f} | {d['gain_priv_k5'][0]:.3f} | {d['gain_priv_k20'][0]:.3f} |")
        rows.append({"setup": setup, "config": label, **{f"{k}_mean": v[0] for k, v in d.items()}, **{f"{k}_ci": v[1] for k, v in d.items()}})
open("results/stress_attack.md", "w").write("\n".join(md) + "\n")
with open("results/stress_attack.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# ---------------- figure ----------------
from plot_stress import make_figure
make_figure()
print("\n".join(md))
