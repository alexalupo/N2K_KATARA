import random
from collections import Counter

from . import disclosure
from .annotate import annotate
from .config import Config
from .crowd import SimulatedCrowd
from .metrics import annotation_scores, f_measure, pattern_scores, repair_pr
from .patterns import build_patterns, discover_candidates, support_pattern
from .repair import add_repairs
from .synth import build_world, make_kb, make_table
from .validation import PatternBelief, touches_sensitive, validate_pattern


def run_table(table, world, kb, cfg, rng, crowd=None):
    """Cleans one table. `kb` is the job's KB and is modified (enrichment = the overlay)."""
    public_kb = kb.copy()        # what an outside adversary could know (before this job's enrichment)
    cands = discover_candidates(table, kb, cfg)
    belief = PatternBelief(build_patterns(cands, kb, cfg.max_patterns))
    avi_vars = len(belief.ambiguous_vars())          # "all variables independent" baseline
    before = belief.top()
    support = support_pattern(cands, kb)
    if crowd is None:
        crowd = SimulatedCrowd(world, table.truth_pattern, cfg.accuracy, cfg.workers, rng,
                               cfg.pool_size, cfg.context_penalty, table.sensitive_cols,
                               cfg.assignment, cfg.worker_budget, cfg.budget_mode == "hard",
                               cfg.context_accuracy)
    muvf_vars = validate_pattern(table, belief, crowd, cfg, rng)
    final = belief.top()
    pattern_q = crowd.n_pattern_q

    ann, piece_stats = annotate(table, final, kb, crowd, cfg)
    add_repairs(table, final, kb, ann, cfg.repair_k_max, cfg.max_repair_cost)

    tp = table.truth_pattern
    res = {
        "table": table.name,
        "support_pr": pattern_scores(support, tp, kb),
        "before_pr": pattern_scores(before, tp, kb),
        "after_pr": pattern_scores(final, tp, kb),
        "final_pattern": str(final),
        "muvf_vars": muvf_vars,
        "avi_vars": avi_vars,
        "pattern_q": pattern_q,
        "fact_q": crowd.n_fact_q,
        "labels": dict(Counter(a.label for a in ann)),
        "piece_stats": {k: dict(v) for k, v in piece_stats.items()},
        "kb_facts_added": len(kb.enriched),
        "skipped_vars": len(belief.skipped_vars),
        "asked_sensitive_var": any(e["kind"] == "pattern" and touches_sensitive(e["var"], table)
                                   for e in crowd.log),
        "budget_violations": crowd.budget_violations,
        "max_worker_sens_cells": max((len(v) for v in crowd.seen_sens.values()), default=0),
        "detection": annotation_scores(table, ann),
        "n_errors": len(table.errors),
        "repair_pr": repair_pr(table, ann, final, cfg.repair_k),
        "repair_f_at_k": [f_measure(*repair_pr(table, ann, final, k))
                          for k in range(1, cfg.repair_k_max + 1)],
        "disclosure": disclosure.analyse(table, crowd.log, crowd.pool_size),
        "question_log": crowd.log,
        "_table": table,
        "_annotations": ann,
        "_final_pattern": final,
        "_public_kb": public_kb,
        "_pool_size": crowd.pool_size,
    }
    return res


def run_all(cfg=None, tables=("countries", "players")):
    cfg = cfg or Config()
    world = build_world(cfg)
    kb = make_kb(world, cfg)
    rng = random.Random(cfg.seed + 2)
    return [run_table(make_table(world, name, cfg, k), world, kb.copy(), cfg, rng)
            for k, name in enumerate(tables)]


def run_batches(cfg=None, table_name="players", n_batches=4, kb_mode="shared"):
    """Clean several batches of the same data source one after another, so that what the KB
    learned in earlier jobs can (or cannot, depending on kb_mode) save questions later."""
    from .overlay import KBSession
    cfg = cfg or Config()
    world = build_world(cfg)
    session = KBSession(make_kb(world, cfg), kb_mode)
    rng = random.Random(cfg.seed + 2)
    results = []
    for b in range(n_batches):
        table = make_table(world, table_name, cfg, 10 + b)
        job_kb = session.begin_job()
        results.append(run_table(table, world, job_kb, cfg, rng))
        session.end_job(job_kb)
    return results, session
