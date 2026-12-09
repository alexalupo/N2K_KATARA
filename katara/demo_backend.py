"""Backend for the web demo: datasets, live tradeoff estimates, the 'what a worker would see' preview,
and the cleaning job that runs with real people (HumanCrowd). Pure standard library plus the katara package."""
import json
import random
import threading
import time

from . import attacks
from .annotate import pieces_of
from .config import Config
from .human_crowd import HumanCrowd, JobCancelled, describe_fact, describe_pattern
from .patterns import build_patterns, discover_candidates
from .pipeline import run_all, run_table
from .synth import build_world, make_kb, make_table
from .validation import PatternBelief, shown_columns, touches_sensitive, var_columns

DATASETS = {
    "patients": {"label": "Patient records (fake)", "world": "real", "default_sensitive": [3],
                 "note": "Fake patients with real cities and countries. The diagnosis is sensitive and is not needed to check city and country."},
    "players": {"label": "Football players (synthetic)", "world": "synthetic", "default_sensitive": [3],
                "note": "Generated names. Nationality is sensitive and also takes part in the cleaning, so hiding it has a cost."},
    "countries": {"label": "Countries (real)", "world": "real", "default_sensitive": [3],
                  "note": "Real countries, capitals, continents and languages."},
}
PRESETS = [("plain", "Show everything (plain KATARA)", {"context": "all", "skip": False}),
           ("hide", "Hide the sensitive columns", {"context": "mask_sensitive", "skip": False}),
           ("hide_skip", "Hide them and never ask about them", {"context": "mask_sensitive", "skip": True}),
           ("needed", "Show only what each question needs", {"context": "minimal", "skip": True})]


def make_cfg(dataset, sens, controls=None, seed=1):
    c = controls or {}
    kw = dict(world=DATASETS[dataset]["world"], n_rows=int(c.get("n_rows", 30)), error_rate=0.1, seed=seed,
              sensitive_cols=tuple(int(x) for x in sens), context_mode=c.get("context", "all"),
              q=int(c.get("q", 2)), pool_size=int(c.get("pool", 8)))
    if c.get("skip"):
        kw.update(pattern_policy="skip_sensitive", annotation_policy="skip_sensitive")
    if c.get("budget"):
        kw.update(assignment="balanced", worker_budget=int(c["budget"]), budget_mode="hard")
    return Config(**kw)


# ------------------------------------------------------------------ the tradeoff estimate
def _metrics(res):
    t, log = res["_table"], res["question_log"]
    pub = attacks.public_only_kb(res["_public_kb"], t)
    blind = res["disclosure"]["blind"]
    infer = attacks.accuracy(t, log, "K1", pub, t.truth_pattern, random.Random(1))
    d = res["disclosure"]
    return {"leak_weak": d["platform"]["combined"] - blind, "leak_infer": infer - blind,
            "sens_seen": d["platform"]["sens_frac"], "worst_worker_cells": res["max_worker_sens_cells"],
            "recall": res["detection"][1], "f1": res["detection"][2], "precision": res["detection"][0],
            "questions": res["pattern_q"] + res["fact_q"], "blind": blind}


_CACHE = {}


def estimate(dataset, sens, controls, n_seeds=6):
    key = json.dumps([dataset, sorted(sens), controls, n_seeds], sort_keys=True)
    if key not in _CACHE:
        runs = []
        for s in range(1, n_seeds + 1):
            runs.append(_metrics(run_all(make_cfg(dataset, sens, controls, s), tables=(dataset,))[0]))
        _CACHE[key] = {k: sum(r[k] for r in runs) / len(runs) for k in runs[0]}
    return _CACHE[key]


def preview(dataset, sens, controls):
    """Everything the owner page needs after a change: what a worker sees + the tradeoff."""
    base = dict(controls or {})
    presets = []
    for pid, label, kw in PRESETS:
        c = dict(base, **kw)
        presets.append({"id": pid, "label": label, "controls": kw, "metrics": estimate(dataset, sens, c)})
    return {"worker_view": worker_view(dataset, sens, controls), "yours": estimate(dataset, sens, controls),
            "presets": presets, "dataset": DATASETS[dataset]}


# ------------------------------------------------------------------ "what a worker would see"
def worker_view(dataset, sens, controls):
    cfg = make_cfg(dataset, sens, controls)
    world = build_world(cfg); kb = make_kb(world, cfg); table = make_table(world, dataset, cfg)
    belief = PatternBelief(build_patterns(discover_candidates(table, kb, cfg), kb, cfg.max_patterns))
    open_vars = belief.ambiguous_vars() or belief.variables()
    if cfg.pattern_policy == "skip_sensitive":
        open_vars = [v for v in open_vars if not touches_sensitive(v, table)] or open_vars
    var = max(open_vars, key=lambda v: (belief.entropy(v), v))
    marg = belief.marginal(var)
    options = sorted(marg, key=lambda o: (-marg[o], str(o)))
    question, labels = describe_pattern(table, var, options)
    cols = var_columns(var)
    rows = list(range(min(4, len(table.rows))))

    def view(mode):
        shown = shown_columns(var, table, mode)
        return {"columns": [{"name": table.columns[c], "shown": c in shown, "sensitive": c in table.sensitive_cols,
                             "asked": c in cols} for c in range(len(table.columns))],
                "rows": [[table.rows[r][c] if c in shown else None for c in range(len(table.columns))] for r in rows]}

    piece = pieces_of(table.truth_pattern)[-1]
    pcols = [piece[1]] if piece[0] == "t" else [piece[1], piece[2]]
    row = table.rows[0]
    return {"question": question, "options": labels, "plain": view("all"), "yours": view(cfg.context_mode),
            "fact_example": {"statement": describe_fact(piece, [row[c] for c in pcols]),
                             "shows": [table.columns[c] for c in pcols],
                             "touches_sensitive": any(c in table.sensitive_cols for c in pcols)},
            "skip_note": ("Questions about a sensitive column are never sent to workers." if cfg.annotation_policy == "skip_sensitive" else "")}


# ------------------------------------------------------------------ the cleaning job (real people)
class JobManager:
    def __init__(self):
        self.lock = threading.Lock()
        self.job = None

    def start(self, dataset, sens, controls, human_votes=1, seed=1):
        self.cancel()
        cfg = make_cfg(dataset, sens, controls, seed)
        world = build_world(cfg); kb = make_kb(world, cfg); table = make_table(world, dataset, cfg)
        rng = random.Random(seed + 2)
        crowd = HumanCrowd(world, table.truth_pattern, cfg.accuracy, cfg.workers, rng, table, human_votes=human_votes,
                           task_timeout=float((controls or {}).get("timeout", 600)), pool_size=cfg.pool_size,
                           sens_cols=table.sensitive_cols, assignment=cfg.assignment, budget=cfg.worker_budget,
                           hard_budget=cfg.budget_mode == "hard")
        job = {"state": "running", "dataset": dataset, "cfg": cfg, "table": table, "crowd": crowd, "result": None,
               "error": None, "started": time.time(), "controls": controls or {}, "sens": list(sens)}

        def run():
            try:
                res = run_table(table, world, kb.copy(), cfg, rng, crowd=crowd)
                job["result"] = self._summarise(table, res, crowd)
                job["state"] = "done"
            except JobCancelled:
                job["state"] = "cancelled"
            except Exception as e:                       # surface it in the UI instead of dying silently
                job["state"], job["error"] = "error", f"{type(e).__name__}: {e}"
        job["thread"] = threading.Thread(target=run, daemon=True)
        with self.lock:
            self.job = job
        job["thread"].start()
        return self.status()

    def _summarise(self, table, res, crowd):
        pat_cols = table.truth_pattern.columns
        wrong = {r for (r, _c) in table.errors}
        rows = []
        for a in res["_annotations"]:
            fix = None
            if a.repairs and len(a.repairs[0][0]) == len(pat_cols):
                fix = {table.columns[c]: v for c, v in zip(pat_cols, a.repairs[0][0])}
            rows.append({"i": a.row_id, "values": table.rows[a.row_id], "label": a.label,
                         "truly_wrong": a.row_id in wrong, "fix": fix})
        m = _metrics(res)
        return {"columns": table.columns, "sensitive": table.sensitive_cols, "rows": rows,
                "detection": {"precision": res["detection"][0], "recall": res["detection"][1], "f1": res["detection"][2]},
                "questions": {"pattern": res["pattern_q"], "annotation": res["fact_q"],
                              "human_answers": sum(crowd.answered.values())},
                "leakage": {"weak": m["leak_weak"], "inference_aware": m["leak_infer"], "sensitive_cells_seen": m["sens_seen"],
                            "worst_worker_cells": m["worst_worker_cells"], "blind": m["blind"]}}

    def crowd(self):
        return self.job["crowd"] if self.job else None

    def status(self):
        j = self.job
        if not j:
            return {"state": "idle"}
        c = j["crowd"]
        with c.cond:
            awaiting = c.task is not None
            got = len(c.task["answers"]) if awaiting else 0
            exposure = [{"worker": w + 1, "sensitive_seen": len(c.seen_sens[w]), "answered": c.answered.get(w, 0)}
                        for w in range(c.pool_size)]
            events = list(c.events[-8:])
        return {"state": j["state"], "dataset": j["dataset"], "error": j["error"], "auto": c.auto,
                "awaiting_human": awaiting, "answers_so_far": got, "human_votes_needed": c.human_votes,
                "pattern_q": c.n_pattern_q, "fact_q": c.n_fact_q, "budget": c.budget, "events": events,
                "exposure": exposure, "result": j["result"], "sensitive": j["sens"], "columns": j["table"].columns}

    def fast_forward(self):
        if self.job:
            self.job["crowd"].fast_forward()

    def cancel(self):
        if self.job and self.job["state"] == "running":
            self.job["crowd"].cancel()
            self.job["thread"].join(timeout=3)
