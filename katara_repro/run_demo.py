"""python run_demo.py [--seed 7] [--kb-coverage 0.8] [--accuracy 0.9] [--show-question]"""
import argparse
import random

from katara.config import Config
from katara.pipeline import run_all
from katara.patterns import build_patterns, discover_candidates
from katara.synth import build_world, make_kb, make_table
from katara.validation import PatternBelief, PatternQuestion, render_question


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--kb-coverage", type=float, default=0.8)
    ap.add_argument("--accuracy", type=float, default=0.9)
    ap.add_argument("--error-rate", type=float, default=0.1)
    ap.add_argument("--context-mode", choices=["all", "mask_sensitive", "minimal"], default="all")
    ap.add_argument("--scheduler", choices=["muvf", "disclosure_aware"], default="muvf")
    ap.add_argument("--pattern-policy", choices=["validate_all", "skip_sensitive"], default="validate_all")
    ap.add_argument("--annotation-policy", choices=["all", "skip_sensitive"], default="all")
    ap.add_argument("--assignment", choices=["random", "balanced"], default="random")
    ap.add_argument("--worker-budget", type=int, default=None)
    ap.add_argument("--show-question", action="store_true")
    a = ap.parse_args()
    cfg = Config(seed=a.seed, kb_coverage=a.kb_coverage, accuracy=a.accuracy,
                 error_rate=a.error_rate, context_mode=a.context_mode, scheduler=a.scheduler,
                 pattern_policy=a.pattern_policy, annotation_policy=a.annotation_policy,
                 assignment=a.assignment, worker_budget=a.worker_budget)

    if a.show_question:
        world = build_world(cfg)
        kb = make_kb(world, cfg)
        t = make_table(world, "countries", cfg)
        belief = PatternBelief(build_patterns(discover_candidates(t, kb, cfg), kb, cfg.max_patterns))
        var = max(belief.variables(), key=lambda v: (belief.entropy(v), v))
        marg = belief.marginal(var)
        opts = sorted(marg, key=lambda o: (-marg[o], str(o)))
        rows = random.Random(cfg.seed).sample(range(len(t.rows)), cfg.kt)
        print("Example first pattern-validation question (what a worker would see):\n")
        print(render_question(t, PatternQuestion(var, opts, rows, list(range(len(t.columns))))))
        print()

    for r in run_all(cfg):
        d = r["disclosure"]
        print(f"=== table: {r['table']} (injected errors: {r['n_errors']}) ===")
        print("final pattern          :", r["final_pattern"])
        print("pattern P/R  support baseline: %.2f / %.2f" % r["support_pr"])
        print("pattern P/R  ours, before crowd: %.2f / %.2f" % r["before_pr"])
        print("pattern P/R  ours, after crowd : %.2f / %.2f" % r["after_pr"])
        print("variables validated    : MUVF %d vs all-independent %d" % (r["muvf_vars"], r["avi_vars"]))
        print("questions              : %d pattern, %d annotation" % (r["pattern_q"], r["fact_q"]))
        print("row labels             :", r["labels"])
        print("pieces (kb/crowd/error): types", r["piece_stats"]["type"], "| rels", r["piece_stats"]["rel"])
        print("KB facts added         :", r["kb_facts_added"])
        print("error detection P/R/F1 : %.2f / %.2f / %.2f" % r["detection"])
        print("repair P/R at k=%d      : %.2f / %.2f" % ((cfg.repair_k,) + r["repair_pr"]))
        print("-- disclosure (not in the paper) --")
        for who in ("worker_mean", "worker_worst", "platform"):
            m = d[who]
            print("%-13s cells seen %.2f | sensitive seen %.2f | inferred %.2f (precision %.2f) | adversary accuracy %.2f"
                  % (who, m["cells_frac"], m["sens_frac"], m["recovery"], m["precision"], m["combined"]))
        print("blind-guess baseline   : %.2f   (leakage = adversary accuracy - blind)" % d["blind"])
        print()


if __name__ == "__main__":
    main()
