"""Simulated crowd. Each question goes to `workers` distinct workers drawn from a
pool of `pool_size`; the majority answer is used. Every question is logged with the
exact cells it revealed and the worker ids, so disclosure can be measured.

Assignment (disclosure control):
  "random"    uniform random workers (plain KATARA behaviour)
  "balanced"  the workers who have seen the fewest sensitive cells so far (after adding
              this question), ties broken by load, then randomly
  worker_budget  cap on distinct sensitive cells per worker. Soft: if fewer than `workers`
              workers are under budget the question still goes out and a violation is counted.
              Hard: callers check `can_place` first and do not ask what cannot be placed.
"""
from collections import Counter, defaultdict


class SimulatedCrowd:
    def __init__(self, world, truth_pattern, accuracy, workers, rng, pool_size=20,
                 penalty=0.0, sens_cols=(), assignment="random", budget=None, hard_budget=False,
                 context_accuracy=None):
        self.world = world
        self.truth = truth_pattern.assign()
        self.accuracy = accuracy
        self.workers = workers
        self.rng = rng
        self.pool_size = max(pool_size, workers)
        self.penalty = penalty
        self.sens_cols = set(sens_cols)
        self.assignment = assignment
        self.budget = budget
        self.hard_budget = hard_budget
        self.context_accuracy = context_accuracy
        self.seen_sens = defaultdict(set)     # worker -> sensitive cells seen
        self.load = Counter()                 # worker -> questions received
        self.budget_violations = 0
        self.n_pattern_q = 0
        self.n_fact_q = 0
        self.log = []

    def can_place(self, cells):
        """True if `workers` workers could take this question without exceeding the budget."""
        if self.budget is None:
            return True
        new = {(r, c) for (r, c) in cells if c in self.sens_cols}
        ok = sum(1 for w in range(self.pool_size) if len(self.seen_sens[w] | new) <= self.budget)
        return ok >= self.workers

    def _pick(self, cells, exclude=(), k=None):
        k = self.workers if k is None else k
        if k <= 0:
            return []
        new = {(r, c) for (r, c) in cells if c in self.sens_cols}
        pool = [w for w in range(self.pool_size) if w not in exclude]
        if self.assignment == "random" and not (self.hard_budget and self.budget is not None):
            chosen = self.rng.sample(pool, k)
        else:
            order = list(pool)
            self.rng.shuffle(order)
            key = lambda w: (len(self.seen_sens[w] | new), self.load[w])
            ok = [w for w in order if self.budget is None or len(self.seen_sens[w] | new) <= self.budget]
            ok.sort(key=key)
            chosen = ok[:k]
            if len(chosen) < k:
                self.budget_violations += 1
                rest = sorted((w for w in order if w not in chosen), key=key)
                chosen += rest[: k - len(chosen)]
        for w in chosen:
            self.seen_sens[w] |= new
            self.load[w] += 1
        return chosen

    @staticmethod
    def _majority(votes):
        return Counter(votes).most_common(1)[0][0]

    def _pattern_votes(self, q):
        true_val = self.truth.get(q.var)
        if self.context_accuracy and q.context_mode in self.context_accuracy:
            acc = self.context_accuracy[q.context_mode]       # measured (calibrate_llm.py)
        else:
            acc = self.accuracy - self.penalty * q.hidden_frac  # assumed
        votes = []
        for _ in range(self.workers):
            if true_val in q.options and self.rng.random() < acc:
                votes.append(true_val)
            else:
                wrong = [o for o in q.options if o != true_val] or q.options
                votes.append(self.rng.choice(wrong))
        return votes

    def ask_pattern(self, q):
        self.n_pattern_q += 1
        votes = self._pattern_votes(q)
        cells = [(r, c) for r in q.row_ids for c in q.shown_columns]
        self.log.append({"kind": "pattern", "var": q.var, "workers": self._pick(cells), "cells": cells})
        return self._majority(votes)

    def _fact_votes(self, piece, values):
        if piece[0] == "t":
            truth = self.world.kb.has_type(values[0], piece[2])
        else:
            truth = self.world.kb.has_fact(values[0], piece[3], values[1])
        return [truth if self.rng.random() < self.accuracy else (not truth) for _ in range(self.workers)]

    def ask_fact(self, piece, values, cells):
        """piece = ("t", col, type) or ("e", i, j, rel); values = shown cell values."""
        self.n_fact_q += 1
        votes = self._fact_votes(piece, values)
        self.log.append({"kind": "fact", "workers": self._pick(cells), "cells": list(cells)})
        return self._majority(votes)
