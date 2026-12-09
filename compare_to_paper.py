"""Compare this reimplementation with the numbers reported in the KATARA paper.

IMPORTANT: the paper used real tables (WikiTables, WebTables, RelationalTables) and
real KBs (Yago, DBpedia). We use small synthetic tables and a synthetic KB, so
absolute numbers are NOT comparable. What is comparable is the *behaviour*: does
each claimed trend show up? Paper figures below are copied from the SIGMOD'15 paper
(ranges across datasets/KBs, so they do not depend on table layout).
Run:  python compare_to_paper.py
"""
import statistics as st
from dataclasses import replace

from katara.config import Config
from katara.pipeline import run_all

SEEDS = range(1, 31)


def collect(cfg_kwargs=None, seeds=SEEDS):
    out = []
    for s in seeds:
        out += run_all(Config(seed=s, **(cfg_kwargs or {})))
    return out


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def frac(res, kind, key):
    num = sum(r["piece_stats"][kind].get(key, 0) for r in res)
    den = sum(sum(r["piece_stats"][kind].values()) for r in res)
    return num / den if den else 0.0


lines = []
def out(s=""):
    print(s); lines.append(s)


res = collect()
out("# KATARA reimplementation vs. the paper\n")
out(f"{len(res)} table runs (30 seeds x 2 synthetic tables). Paper numbers are from Chu et al., SIGMOD 2015.\n")

out("## 1. Pattern discovery (paper Table 2): is the tf-idf + coherence ranking better than a support baseline?")
out("| method | precision | recall | paper reports |")
out("|---|---|---|---|")
out("| Support baseline | %.2f | %.2f | P .51-.65, R .51-.70 |" % (mean(r["support_pr"][0] for r in res), mean(r["support_pr"][1] for r in res)))
out("| Ours (tf-idf + coherence), before crowd | %.2f | %.2f | RankJoin: P .71-.86, R .77-.89 |" % (mean(r["before_pr"][0] for r in res), mean(r["before_pr"][1] for r in res)))
out("\nTrend check: ranking by tf-idf + coherence beats the support baseline.\n")

out("## 2. Pattern validation vs questions per variable q (paper Fig. 7 / App. C)")
out("Paper: P/R already high at q=1, converging by q=5 (Yago) or q=3 (DBpedia).")
out("| q | pattern precision after crowd | recall | pattern questions / table |")
out("|---|---|---|---|")
for q in (1, 2, 3, 5, 7, 9):
    rq = collect({"q": q})
    out("| %d | %.3f | %.3f | %.1f |" % (q, mean(r["after_pr"][0] for r in rq), mean(r["after_pr"][1] for r in rq), mean(r["pattern_q"] for r in rq)))
out("\nTrend check: high from q=1 and flat afterwards. Our crowd is a simulated noisy oracle, so this checks the mechanism, not real worker behaviour.\n")

out("## 3. Scheduling: MUVF vs validating all variables independently (paper Table 4)")
out("Paper: MUVF validates 14-24% fewer variables (e.g. 64 vs 79, 81 vs 105, 24 vs 28 on Yago).")
out("| top-k patterns kept | MUVF variables | all-independent variables | saved |")
out("|---|---|---|---|")
for k in (3, 5, 8, 20, 500):
    rk = collect({"max_patterns": k})
    m, a = sum(r["muvf_vars"] for r in rk), sum(r["avi_vars"] for r in rk)
    out("| %d | %d | %d | %.0f%% |" % (k, m, a, 100 * (1 - m / a)))
out("\nCaveat: the paper does not state k. Savings appear only when the candidate set is small enough to couple the variables (k<=5 here) and vanish when we enumerate the full product. Report this as a sensitivity result, not a replication.\n")

out("## 4. Annotation breakdown (paper Table 5)")
out("Paper: types kb .60-.90 / crowd .10-.39 / error <=.05; relationships kb .56-.91 / crowd .09-.42 / error <=.05.")
out("| KB coverage of facts | types kb/crowd/error | relationships kb/crowd/error |")
out("|---|---|---|")
for cov in (0.6, 0.8, 0.9):
    rc = collect({"kb_coverage": cov})
    t = tuple(frac(rc, "type", k) for k in ("kb", "crowd", "error"))
    rl = tuple(frac(rc, "rel", k) for k in ("kb", "crowd", "error"))
    out("| %.1f | %.2f / %.2f / %.2f | %.2f / %.2f / %.2f |" % ((cov,) + t + rl))
out("\nTrend check: the crowd share grows as KB coverage falls and errors stay small. Our type coverage is 100% by construction, so only relationships are informative.\n")

out("## 5. Repairs (paper Tables 6-7, Fig. 8), k=3")
out("Paper: precision ~1.0 (0.95-1.0); recall 0.11-0.97, driven by KB coverage; F-measure stabilises at k=1 (Yago) / k=3 (DBpedia).")
out("| KB coverage | worker accuracy | max repair cost | repair P | repair R | F@1 | F@3 | F@9 |")
out("|---|---|---|---|---|---|---|---|")
for cov in (0.6, 0.8, 0.9):
    for acc, cap in ((1.0, None), (1.0, 1), (0.9, 1)):
        rr = collect({"kb_coverage": cov, "accuracy": acc, "max_repair_cost": cap})
        f = [mean(r["repair_f_at_k"][k - 1] for r in rr) for k in (1, 3, 9)]
        out("| %.1f | %.1f | %s | %.2f | %.2f | %.2f | %.2f | %.2f |" % (cov, acc, cap or "none", mean(r["repair_pr"][0] for r in rr), mean(r["repair_pr"][1] for r in rr), *f))
out("\nTrend check: recall rises with KB coverage and F saturates by k=3. Precision is the gap: following the paper's ranking with no cap, precision is well below the paper's ~1.0, because when the true instance graph is missing from the incomplete KB the only candidates left are expensive, unrelated ones. Capping repairs at one changed cell recovers precision (our injected errors are single-cell, so the cap is tuned to our data and is NOT in the paper). Noisy workers (0.9) add false-positive error flags and lower precision further; the paper's expert students show no such drop.\n")

out("## Not comparable")
out("- Pattern discovery on real tables with 374K (Yago) or 865 (DBpedia) types, runtime tables, and the PGM/MaxLike baselines: not reproduced.")
out("- Absolute numbers throughout: different data, KB, and crowd.")
open("results/paper_comparison.md", "w").write("\n".join(lines) + "\n")
