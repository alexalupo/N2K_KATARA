"""A crowd that can include REAL people (demo; not in the KATARA paper).

HumanCrowd looks like SimulatedCrowd to the pipeline, but each question is first offered to the
people who open the worker page. The pipeline thread blocks until `human_votes` people answer
(or the owner fast-forwards, or `task_timeout` passes); the remaining votes up to `workers` are
simulated, so one person can drive a whole job. Everything a person is shown is logged as cells
and counted as exposure, exactly like a simulated worker, so disclosure is measured the same way.

Exposure is counted when a task is SHOWN to a worker, not when they answer: seeing is what leaks.
A hard per-worker budget stops a task from being shown to a worker who would exceed it.
"""
import threading
import time

from .crowd import SimulatedCrowd
from .validation import var_columns

REL_PHRASE = {"locatedIn": "is located in", "hasCapital": "has the capital", "officialLanguage": "has the official language",
              "playsFor": "plays for", "nationality": "has the nationality", "basedIn": "is based in"}


class JobCancelled(Exception):
    pass


def describe_pattern(table, var, options):
    """(question text, option labels) for a pattern-validation variable; shared by workers and the owner preview."""
    cols = var_columns(var)
    nm = lambda c: table.columns[c]
    if var[0] == "t":
        return (f"What is the most accurate type of the column \u201c{nm(cols[0])}\u201d?", [str(o) for o in options])
    return (f"How are the columns \u201c{nm(cols[0])}\u201d and \u201c{nm(cols[1])}\u201d related?",
            [f"{nm(i)} {REL_PHRASE.get(rel, rel)} {nm(j)}" for i, j, rel in options])


def describe_fact(piece, values):
    if piece[0] == "t":
        return f"\u201c{values[0]}\u201d is a {piece[2].lower()}."
    return f"\u201c{values[0]}\u201d {REL_PHRASE.get(piece[3], piece[3])} \u201c{values[1]}\u201d."


class HumanCrowd(SimulatedCrowd):
    def __init__(self, world, truth_pattern, accuracy, workers, rng, table, human_votes=1, task_timeout=600.0, **kw):
        super().__init__(world, truth_pattern, accuracy, workers, rng, **kw)
        self.table = table
        self.human_votes = max(0, min(human_votes, workers))
        self.task_timeout = task_timeout
        self.cond = threading.Condition()
        self.task = None            # {"payload": ..., "cells": [...], "answers": {worker: idx}, "served": set()}
        self.auto = False
        self.cancelled = False
        self.next_id = 1
        self.answered = {}          # worker -> number of answers
        self.events = []            # human-readable history for the owner page

    # ------------------------------------------------------------------ rendering
    def _name(self, c):
        return self.table.columns[c]

    def _pattern_payload(self, q):
        question, labels = describe_pattern(self.table, q.var, q.options)
        return {"kind": "pattern", "question": question, "options": labels,
                "columns": [self._name(c) for c in q.shown_columns],
                "rows": [[self.table.rows[r][c] for c in q.shown_columns] for r in q.row_ids],
                "withheld": len(self.table.columns) - len(q.shown_columns)}

    def _fact_payload(self, piece, values):
        return {"kind": "fact", "question": "Is this statement true?", "statement": describe_fact(piece, values),
                "options": ["Yes", "No"], "columns": [], "rows": [], "withheld": 0}

    # ------------------------------------------------------------------ the worker side
    def _sens_of(self, cells):
        return {(r, c) for (r, c) in cells if c in self.sens_cols}

    def next_for(self, worker):
        """What `worker` should see now: (payload or None, reason)."""
        with self.cond:
            t = self.task
            if t is None:
                return None, "No task right now. The next question appears here when the system needs one."
            if worker in t["answers"]:
                return None, "You answered this one. Waiting for the next question."
            new = self._sens_of(t["cells"])
            if self.budget is not None and len(self.seen_sens[worker] | new) > self.budget:
                return None, "You have reached the limit of sensitive data one worker may see, so you will not get more tasks."
            if worker not in t["served"]:                      # seeing is what leaks
                t["served"].add(worker)
                self.seen_sens[worker] |= new
                self.load[worker] += 1
            return dict(t["payload"], id=t["id"]), ""

    def submit(self, worker, task_id, answer):
        with self.cond:
            t = self.task
            if t is None or t["id"] != task_id:
                return False, "That question is no longer open."
            if worker in t["answers"] or worker not in t["served"]:
                return False, "You cannot answer this question."
            if not (0 <= answer < len(t["payload"]["options"])):
                return False, "Pick one of the options."
            t["answers"][worker] = answer
            self.answered[worker] = self.answered.get(worker, 0) + 1
            self.cond.notify_all()
            return True, "Thanks."

    # ------------------------------------------------------------------ the pipeline side
    def _offer(self, payload, cells):
        """Offer a task to people; returns [(worker, option_index)] (possibly empty)."""
        if self.human_votes == 0 or self.auto:
            return []
        with self.cond:
            if self.cancelled:
                raise JobCancelled()
            tid, self.next_id = self.next_id, self.next_id + 1
            self.task = {"id": tid, "payload": payload, "cells": cells, "answers": {}, "served": set()}
            deadline = time.time() + self.task_timeout
            while not self.cancelled and not self.auto and len(self.task["answers"]) < self.human_votes and time.time() < deadline:
                self.cond.wait(timeout=0.25)
            got = list(self.task["answers"].items())
            self.task = None
            if self.cancelled:
                raise JobCancelled()
            return got

    def _finish(self, kind, cells, humans, summary, var=None):
        ids = [w for w, _ in humans]
        sim_ids = self._pick(cells, exclude=ids, k=self.workers - len(ids))
        entry = {"kind": kind, "workers": ids + sim_ids, "cells": cells, "humans": len(ids)}
        if var is not None:
            entry["var"] = var                                   # same fields as SimulatedCrowd's log
        self.log.append(entry)
        who = ", ".join([f"Worker {w + 1}" for w in ids] + [f"simulated {w + 1}" for w in sim_ids])
        self.events.append(f"{kind} question {len(self.log)}: {summary} ({who})")

    def ask_pattern(self, q):
        self.n_pattern_q += 1
        cells = [(r, c) for r in q.row_ids for c in q.shown_columns]
        sim = self._pattern_votes(q)
        humans = self._offer(self._pattern_payload(q), cells)
        votes = [q.options[i] for _, i in humans] + sim[len(humans):]
        answer = self._majority(votes)
        self._finish("pattern", cells, humans, f"validated a pattern variable", var=q.var)
        return answer

    def ask_fact(self, piece, values, cells):
        self.n_fact_q += 1
        cells = list(cells)
        sim = self._fact_votes(piece, values)
        humans = self._offer(self._fact_payload(piece, values), cells)
        votes = [i == 0 for _, i in humans] + sim[len(humans):]
        answer = self._majority(votes)
        self._finish("fact", cells, humans, "checked a statement")
        return answer

    # ------------------------------------------------------------------ control
    def fast_forward(self):
        with self.cond:
            self.auto = True
            self.cond.notify_all()

    def cancel(self):
        with self.cond:
            self.cancelled = True
            self.cond.notify_all()

    def worker_stats(self, worker):
        with self.cond:
            return {"worker": worker, "answered": self.answered.get(worker, 0),
                    "sensitive_seen": len(self.seen_sens[worker]), "budget": self.budget}
