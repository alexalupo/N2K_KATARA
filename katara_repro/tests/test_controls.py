import random
import unittest

from katara.config import Config
from katara.crowd import SimulatedCrowd
from katara.overlay import KBSession
from katara.patterns import Pattern
from katara.pipeline import run_all, run_batches
from katara.synth import Table, build_world, make_kb, make_table
from katara.validation import (PatternBelief, shown_columns, var_disclosure,
                               validate_pattern)


def tiny_table():
    rows = [["a", "x", "s1"], ["b", "y", "s2"]]
    return Table("t", ["id", "mid", "secret"], rows, [r[:] for r in rows], {}, None, 0, [2])


class ContextModeTests(unittest.TestCase):
    def test_shown_columns(self):
        t = tiny_table()
        self.assertEqual(shown_columns(("t", 1), t, "all"), [0, 1, 2])
        self.assertEqual(shown_columns(("t", 1), t, "minimal"), [1])
        self.assertEqual(shown_columns(("t", 1), t, "mask_sensitive"), [0, 1])      # secret hidden
        self.assertEqual(shown_columns(("e", 0, 2), t, "mask_sensitive"), [0, 1, 2])  # asked, so shown

    def test_mask_sensitive_never_leaks_unasked_sensitive_cells(self):
        for r in run_all(Config(context_mode="mask_sensitive", pattern_policy="skip_sensitive")):
            for e in r["question_log"]:
                if e["kind"] == "pattern":
                    self.assertFalse(any(c == 3 for (_, c) in e["cells"]))


class AssignmentTests(unittest.TestCase):
    def _crowd(self, **kw):
        w = build_world(Config())
        p = Pattern.from_dict({("t", 0): "Country"})
        return SimulatedCrowd(w, p, 1.0, 3, random.Random(1), 10, sens_cols=[3], **kw)

    def test_balanced_spreads_exposure(self):
        for assignment in ("random", "balanced"):
            c = self._crowd(assignment=assignment)
            for r in range(60):
                c.ask_fact(("t", 3, "Country"), ["x"], [(r, 3)])
            spread = max(len(v) for v in c.seen_sens.values()) - min(len(c.seen_sens[w]) for w in range(10))
            if assignment == "balanced":
                self.assertLessEqual(spread, 1)       # 60 cells * 3 views / 10 workers = 18 each
            else:
                self.assertGreater(spread, 1)

    def test_budget_respected_when_feasible(self):
        c = self._crowd(assignment="balanced", budget=18)
        for r in range(60):
            c.ask_fact(("t", 3, "Country"), ["x"], [(r, 3)])
        self.assertEqual(c.budget_violations, 0)
        self.assertLessEqual(max(len(v) for v in c.seen_sens.values()), 18)

    def test_budget_violations_counted_when_infeasible(self):
        c = self._crowd(assignment="balanced", budget=5)
        for r in range(60):
            c.ask_fact(("t", 3, "Country"), ["x"], [(r, 3)])
        self.assertGreater(c.budget_violations, 0)


class HardBudgetTests(unittest.TestCase):
    def test_hard_budget_is_never_exceeded(self):
        for r in run_all(Config(assignment="balanced", worker_budget=10, budget_mode="hard")):
            self.assertLessEqual(r["max_worker_sens_cells"], 10)
            self.assertEqual(r["budget_violations"], 0)

    def test_hard_budget_costs_detection_recall(self):
        free = run_all(Config(assignment="balanced"))
        capped = run_all(Config(assignment="balanced", worker_budget=5, budget_mode="hard"))
        for a, b in zip(free, capped):
            self.assertLess(b["fact_q"], a["fact_q"])
            self.assertLess(b["detection"][1], a["detection"][1])

    def test_soft_budget_only_counts_violations(self):
        for r in run_all(Config(assignment="balanced", worker_budget=5, budget_mode="soft")):
            self.assertGreater(r["budget_violations"], 0)
            self.assertGreater(r["max_worker_sens_cells"], 5)


class PolicyTests(unittest.TestCase):
    def test_annotation_skip_sensitive_sends_no_sensitive_cells(self):
        base = run_all(Config())
        skip = run_all(Config(annotation_policy="skip_sensitive"))
        for b, s in zip(base, skip):
            facts = [e for e in s["question_log"] if e["kind"] == "fact"]
            self.assertFalse(any(c == 3 for e in facts for (_, c) in e["cells"]))
            self.assertLess(s["fact_q"], b["fact_q"])
            self.assertLessEqual(s["detection"][1], b["detection"][1])     # the price: lower recall
            self.assertIn("partially_verified", s["labels"])

    def test_pattern_skip_sensitive_asks_nothing_about_sensitive_variables(self):
        res = run_all(Config(pattern_policy="skip_sensitive"))
        # only `players` has an ambiguous variable touching the sensitive column; `countries` has none
        self.assertEqual([r["skipped_vars"] > 0 for r in res], [False, True])
        for r in res:
            for e in r["question_log"]:
                if e["kind"] == "pattern":
                    self.assertNotIn(3, e["var"][1:])

    def test_full_lockdown_cuts_platform_leakage(self):
        a = run_all(Config())
        b = run_all(Config(context_mode="mask_sensitive", pattern_policy="skip_sensitive",
                           annotation_policy="skip_sensitive"))
        for x, y in zip(a, b):
            self.assertLess(y["disclosure"]["platform"]["sens_frac"],
                            x["disclosure"]["platform"]["sens_frac"])
            self.assertLessEqual(y["disclosure"]["platform"]["combined"],
                                 x["disclosure"]["platform"]["combined"])


class SchedulerTests(unittest.TestCase):
    def test_disclosure_aware_prefers_low_disclosure_variable(self):
        t = tiny_table()
        # two equally uncertain variables, one touches the sensitive column
        pats = [(Pattern.from_dict({("t", 1): "A", ("t", 2): "C"}), 0.25),
                (Pattern.from_dict({("t", 1): "A", ("t", 2): "D"}), 0.25),
                (Pattern.from_dict({("t", 1): "B", ("t", 2): "C"}), 0.25),
                (Pattern.from_dict({("t", 1): "B", ("t", 2): "D"}), 0.25)]
        self.assertGreater(var_disclosure(("t", 2), t, [2]), var_disclosure(("t", 1), t, [1]))

        class Spy:
            def __init__(self): self.vars = []
            def ask_pattern(self, q):
                self.vars.append(q.var); return q.options[0]

        order = {}
        for sched in ("muvf", "disclosure_aware"):
            spy = Spy()
            validate_pattern(t, PatternBelief(pats), spy, Config(scheduler=sched, context_mode="minimal", q=1, kt=1),
                             random.Random(0))
            order[sched] = spy.vars[0]
        self.assertEqual(order["muvf"], ("t", 2))              # tie broken toward the larger variable: the sensitive one
        self.assertEqual(order["disclosure_aware"], ("t", 1))  # low-disclosure variable goes first

    def test_scheduler_changes_nothing_when_variables_are_independent(self):
        a = run_all(Config(context_mode="mask_sensitive", scheduler="muvf"))
        b = run_all(Config(context_mode="mask_sensitive", scheduler="disclosure_aware"))
        self.assertEqual([x["after_pr"] for x in a], [x["after_pr"] for x in b])


class SetupTests(unittest.TestCase):
    """The controls must hold for every choice of sensitive columns, not just the default."""
    EXPECTED = {"A": {"countries": [3], "players": [3]},
                "B": {"countries": [1], "players": [1]},
                "C": {"countries": [2, 3], "players": [2, 3]}}

    def test_setup_columns(self):
        for setup, per_table in self.EXPECTED.items():
            cfg = Config(sensitive_setup=setup)
            w = build_world(cfg)
            for name, cols in per_table.items():
                self.assertEqual(make_table(w, name, cfg).sensitive_cols, cols)

    def test_policies_hold_in_every_setup(self):
        for setup, per_table in self.EXPECTED.items():
            res = run_all(Config(sensitive_setup=setup, context_mode="mask_sensitive",
                                 pattern_policy="skip_sensitive", annotation_policy="skip_sensitive"))
            for r in res:
                sens = set(per_table[r["table"]])
                for e in r["question_log"]:
                    self.assertFalse(sens & {c for (_, c) in e["cells"]}, f"setup {setup} {r['table']} {e['kind']}")
                self.assertEqual(r["disclosure"]["platform"]["sens_frac"], 0.0)

    def test_hard_budget_holds_in_every_setup(self):
        for setup in self.EXPECTED:
            for r in run_all(Config(sensitive_setup=setup, assignment="balanced", worker_budget=8, budget_mode="hard")):
                self.assertLessEqual(r["max_worker_sens_cells"], 8)
                self.assertEqual(r["budget_violations"], 0)

    def test_more_sensitive_columns_cost_more_recall_when_skipping(self):
        rec = {}
        for setup in "AC":
            res = [r for s in range(1, 6) for r in run_all(Config(seed=s, sensitive_setup=setup, annotation_policy="skip_sensitive"))]
            rec[setup] = sum(r["detection"][1] for r in res) / len(res)
        self.assertLess(rec["C"], rec["A"])


class OverlayTests(unittest.TestCase):
    def test_modes(self):
        out = {}
        for mode in ("shared", "local", "promote"):
            res, sess = run_batches(Config(), "players", 3, mode)
            out[mode] = (sum(r["fact_q"] for r in res), sess.promoted, sess.promoted_sensitive)
        self.assertGreater(out["shared"][2], 0)          # paper behaviour leaks sensitive facts into the shared KB
        self.assertEqual(out["promote"][2], 0)
        self.assertEqual(out["local"][1], 0)
        self.assertLessEqual(out["shared"][0], out["promote"][0])
        self.assertLessEqual(out["promote"][0], out["local"][0])   # reuse saves questions

    def test_local_job_does_not_touch_base(self):
        cfg = Config(); w = build_world(cfg); base = make_kb(w, cfg)
        n = base.n_facts
        s = KBSession(base, "local")
        job = s.begin_job()
        job.enrich_fact("x", "r", "y", sensitive=True)
        s.end_job(job)
        self.assertEqual(base.n_facts, n)
        self.assertFalse(s.shared.has_fact("x", "r", "y"))


if __name__ == "__main__":
    unittest.main()
