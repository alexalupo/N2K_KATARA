"""Re-run the pattern-accuracy side of the tradeoff with MEASURED per-context worker accuracy.

Takes the output of calibrate_llm.py and uses its per-call accuracy by context mode as
Config.context_accuracy, in place of the assumed context_penalty. Applies to pattern questions on
the synthetic tables, so it transfers the real-countries calibration by assumption.

  python rerun_with_calibration.py --calibration results/llm_calibration.json --headers named
  python rerun_with_calibration.py --calibration results/llm_calibration_MOCK.json --allow-mock   # plumbing test
"""
import argparse
import json
import statistics as st

from katara.config import Config
from katara.pipeline import run_all

SKP, SKA = {"pattern_policy": "skip_sensitive"}, {"annotation_policy": "skip_sensitive"}
CONFIGS = [
    ("plain KATARA", {}),
    ("mask context", {"context_mode": "mask_sensitive"}),
    ("minimal context", {"context_mode": "minimal"}),
    ("mask + skip pattern", {"context_mode": "mask_sensitive", **SKP}),
    ("minimal + skip both", {"context_mode": "minimal", **SKP, **SKA}),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibration", default="results/llm_calibration.json")
    ap.add_argument("--headers", choices=["named", "anonymous"], default="named")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--q", type=int, default=1, help="questions per variable; q=1 is where accuracy matters most")
    ap.add_argument("--allow-mock", action="store_true")
    a = ap.parse_args()
    cal = json.load(open(a.calibration))
    if cal["model"] == "MOCK" and not a.allow_mock:
        raise SystemExit("this calibration came from the offline mock; pass --allow-mock to test the plumbing")
    acc = cal["accuracy_by_context"][a.headers]
    tag = "_MOCK" if cal["model"] == "MOCK" else ""
    lines = [f"# Pattern accuracy with measured worker accuracy{' (MOCK: PLUMBING TEST, NOT A RESULT)' if tag else ''}\n",
             f"Calibration: model `{cal['model']}`, headers `{a.headers}`, per-call accuracy by context: "
             + ", ".join(f"{k} {v:.3f}" for k, v in acc.items()) + f". q={a.q}, {a.seeds} seeds x 2 tables.\n",
             "| configuration | pattern precision, accuracy fixed at 0.90 | pattern precision, measured accuracy | variables asked |",
             "|---|---|---|---|"]
    for label, kw in CONFIGS:
        base, meas, asked = [], [], []
        for s in range(1, a.seeds + 1):
            for r in run_all(Config(seed=s, q=a.q, **kw)):
                base.append(r["after_pr"][0])
            for r in run_all(Config(seed=s, q=a.q, context_accuracy=acc, **kw)):
                meas.append(r["after_pr"][0]); asked.append(r["muvf_vars"])
        lines.append(f"| {label} | {st.mean(base):.3f} | {st.mean(meas):.3f} | {st.mean(asked):.2f} |")
    lines.append("\nWorker accuracy applies to pattern questions only. Skipped variables are decided from the KB ranking and never reach a worker.")
    out = f"results/calibrated_tradeoff{tag}.md"
    open(out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines)); print("wrote", out)


if __name__ == "__main__":
    main()
