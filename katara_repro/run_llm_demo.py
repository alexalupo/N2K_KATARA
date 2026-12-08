"""Run the whole KATARA pipeline on the REAL-countries table with LLM workers, next to the simulated crowd.

  python run_llm_demo.py --dry-run                  # offline mock model (plumbing only)
  python run_llm_demo.py --max-calls 600            # real run (needs ANTHROPIC_API_KEY); ~ 3 calls per question

Shows whether the 'noisy expert' assumption behind the simulated crowd (accuracy 0.9, independent errors)
resembles a real model: pattern quality, false-positive / false-negative error flags, invalid replies.
Calls are cached in results/llm_cache.jsonl and capped by --max-calls.
"""
import argparse
import random

from katara.config import Config
from katara.llm_worker import (DEFAULT_MODEL, AnthropicClient, BudgetExceeded, CachedClient, LLMCrowd, MockLLM)
from katara.pipeline import run_table
from katara.synth import build_world, make_kb, make_table


def truthful_mock(flip=0.05):
    import hashlib

    def fn(prompt, worker, temperature, meta):
        h = int(hashlib.sha256(f"{prompt}|{worker}".encode()).hexdigest(), 16) % 1000 / 1000
        if meta.get("kind") == "pattern":
            t = meta.get("truth_index")
            return str((t if t is not None else 0) + 1)
        return ("YES" if meta["truth"] else "NO") if h >= flip else ("NO" if meta["truth"] else "YES")
    return fn


def report(name, r, extra=""):
    print(f"--- {name} ---")
    print("pattern P/R after crowd : %.2f / %.2f" % r["after_pr"])
    print("questions               : %d pattern, %d annotation" % (r["pattern_q"], r["fact_q"]))
    print("row labels              :", r["labels"])
    print("error detection P/R/F1  : %.2f / %.2f / %.2f   (injected errors: %d)" % (*r["detection"], r["n_errors"]))
    print("repair P/R at k=3       : %.2f / %.2f" % r["repair_pr"])
    if extra:
        print(extra)
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-calls", type=int, default=600)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--cache", default="results/llm_cache.jsonl")
    ap.add_argument("--temperature", type=lambda x: None if x.lower() == "none" else float(x), default=0.7,
                    help='sampling temperature, or "none" to omit it (some models reject the parameter)')
    ap.add_argument("--context-mode", choices=["all", "mask_sensitive", "minimal"], default="all")
    ap.add_argument("--anonymous", action="store_true", help="hide column headers from the workers")
    ap.add_argument("--error-rate", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    cfg = Config(world="real", n_rows=30, error_rate=a.error_rate, seed=a.seed, context_mode=a.context_mode)
    world = build_world(cfg)
    kb = make_kb(world, cfg)
    table = make_table(world, "countries", cfg)

    sim = run_table(table, world, kb.copy(), cfg, random.Random(5))
    report("simulated crowd (accuracy %.1f, independent errors)" % cfg.accuracy, sim)

    inner = MockLLM(truthful_mock()) if a.dry_run else AnthropicClient(a.model)
    client = CachedClient(inner, None if a.dry_run else a.cache, None if a.dry_run else a.max_calls,
                          "mock" if a.dry_run else a.model)
    rng = random.Random(5)
    crowd = LLMCrowd(world, table.truth_pattern, cfg.workers, rng, table, client, a.temperature, a.anonymous,
                     pool_size=cfg.pool_size, sens_cols=table.sensitive_cols,
                     context_accuracy=None)
    try:
        llm = run_table(table, world, kb.copy(), cfg, rng, crowd=crowd)
    except BudgetExceeded as e:
        print("STOPPED:", e, "- rerun with a higher --max-calls; cached answers are reused.")
        return
    label = ("MOCK (offline; numbers mean nothing about any real model)" if a.dry_run else f"LLM workers: {a.model}")
    report(label, llm, f"LLM calls: {crowd.calls} (uncached {client.calls}, cache hits {client.hits}); invalid replies: {crowd.invalid}")


if __name__ == "__main__":
    main()
