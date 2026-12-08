"""Measure how much an LLM worker's accuracy depends on the context shown (project work).

Builds a bank of pattern-validation questions on the REAL-countries table, shows each under every
combination of  context mode x header mode x tuples shown, asks `workers` LLM calls per question, and
reports accuracy with Wilson 95% intervals. Output feeds `Config.context_accuracy` (see
rerun_with_calibration.py), replacing the assumed `context_penalty`.

  python calibrate_llm.py --dry-run                       # offline, mock model: tests the plumbing only
  python calibrate_llm.py --max-calls 300                 # small real run (needs ANTHROPIC_API_KEY)
  python calibrate_llm.py --n 20 --max-calls 3000         # full run

Conditions: context in {all, mask_sensitive, minimal} x headers in {named, anonymous} x kt in {1, 5}.
Calls = ambiguous variables x conditions x n x workers (the script prints the exact number first).
Everything is cached in results/llm_cache.jsonl, so reruns and interrupted runs cost nothing extra.
"""
import argparse
import itertools
import json
import math
import random
import re

from katara.config import Config
from katara.llm_worker import (DEFAULT_MODEL, AnthropicClient, BudgetExceeded, CachedClient, MockLLM,
                               parse_choice, pattern_prompt)
from katara.patterns import build_patterns, discover_candidates
from katara.synth import build_world, make_kb, make_table
from katara.validation import PatternBelief, PatternQuestion, hidden_fraction, shown_columns

CONTEXTS = ("all", "mask_sensitive", "minimal")


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def mock_fn(prompt, worker, temperature, meta):
    """Offline mock whose accuracy drops when context is hidden and headers are anonymous.
    Exists only to exercise the code; its numbers mean nothing about any real model."""
    import hashlib
    n_opts = len(re.findall(r"^\s+\(\d+\)", prompt, re.M))
    acc = {"all": 0.97, "mask_sensitive": 0.95, "minimal": 0.85}[meta.get("context_mode", "all")]
    if meta.get("anonymous"):
        acc -= 0.10
    h = int(hashlib.sha256(f"{prompt}|{worker}".encode()).hexdigest(), 16) % 1000 / 1000
    t = meta.get("truth_index")
    if t is None:
        return "1"
    return str(t + 1) if h < acc else str((t + 1) % max(n_opts, 1) + 1)


def question_bank(cfg, n, seed):
    world = build_world(cfg)
    kb = make_kb(world, cfg)
    table = make_table(world, "countries", cfg)
    belief = PatternBelief(build_patterns(discover_candidates(table, kb, cfg), kb, cfg.max_patterns))
    truth = table.truth_pattern.assign()
    items = []
    for var in belief.ambiguous_vars():
        marg = belief.marginal(var)
        options = sorted(marg, key=lambda o: (-marg[o], str(o)))
        if truth[var] in options:
            items.append((var, options))
    return table, items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10, help="questions per variable per condition")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--temperature", type=lambda x: None if x.lower() == "none" else float(x), default=0.7,
                    help='sampling temperature, or "none" to omit it (some models reject the parameter)')
    ap.add_argument("--max-calls", type=int, default=500, help="cap on UNCACHED LLM calls")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--cache", default="results/llm_cache.jsonl")
    ap.add_argument("--out", default="results/llm_calibration.json")
    ap.add_argument("--dry-run", action="store_true", help="use the offline mock instead of the API")
    a = ap.parse_args()

    cfg = Config(world="real", n_rows=30, error_rate=0.0, seed=1)
    table, items = question_bank(cfg, a.n, 1)
    conds = list(itertools.product(CONTEXTS, (False, True), (1, 5)))
    total = len(items) * len(conds) * a.n * a.workers
    print(f"{len(items)} ambiguous variables x {len(conds)} conditions x {a.n} questions x {a.workers} workers = {total} calls (before cache)")
    inner = MockLLM(mock_fn) if a.dry_run else AnthropicClient(a.model)
    out_path = a.out.replace(".json", "_MOCK.json") if a.dry_run else a.out
    # the call cap protects real API spend; the offline mock is free, so it is uncapped
    client = CachedClient(inner, None if a.dry_run else a.cache, None if a.dry_run else a.max_calls,
                          "mock" if a.dry_run else a.model)

    rng = random.Random(7)
    rows = []
    try:
        for (mode, anon, kt) in conds:
            call_ok = call_n = q_ok = q_n = invalid = 0
            for var, options in items:
                truth = table.truth_pattern.assign()[var]
                cols = [var[1]] if var[0] == "t" else [var[1], var[2]]
                eligible = list(range(len(table.rows)))
                for i in range(a.n):
                    shown = shown_columns(var, table, mode)
                    q = PatternQuestion(var, options, rng.sample(eligible, kt), shown,
                                        hidden_fraction(var, table, shown), mode)
                    prompt = pattern_prompt(table, q, anon)
                    meta = {"truth_index": options.index(truth), "context_mode": mode, "anonymous": anon}
                    votes = []
                    for w in range(a.workers):
                        idx = parse_choice(client.complete(prompt, w, a.temperature, meta), len(options))
                        if idx is None:
                            invalid += 1
                        votes.append(idx)
                        call_n += 1
                        call_ok += idx == options.index(truth)
                    top = max(set(votes), key=votes.count)
                    q_n += 1
                    q_ok += top == options.index(truth)
            rows.append({"context": mode, "headers": "anonymous" if anon else "named", "kt": kt,
                         "per_call_accuracy": wilson(call_ok, call_n), "question_majority_accuracy": wilson(q_ok, q_n),
                         "n_calls": call_n, "n_questions": q_n, "invalid": invalid})
            print(f"{mode:15s} {'anon ' if anon else 'named'} kt={kt}: per-call acc {call_ok / call_n:.3f}  majority acc {q_ok / q_n:.3f}  invalid {invalid}", flush=True)
    except BudgetExceeded as e:
        print("STOPPED:", e, "- rerun with a higher --max-calls; cached answers are reused.")
    acc = {}
    for r in rows:
        if r["kt"] == 5:
            acc.setdefault(r["headers"], {})[r["context"]] = r["per_call_accuracy"][0]
    json.dump({"model": "MOCK" if a.dry_run else a.model, "temperature": a.temperature, "workers": a.workers,
               "n_per_variable": a.n, "uncached_calls": client.calls, "cache_hits": client.hits,
               "variables": [str(v) for v, _ in items], "conditions": rows, "accuracy_by_context": acc},
              open(out_path, "w"), indent=1)
    print(f"wrote {out_path} (uncached calls: {client.calls}, cache hits: {client.hits})")


if __name__ == "__main__":
    main()
