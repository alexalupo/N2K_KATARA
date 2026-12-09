import random
import unittest

from katara import disclosure
from katara.config import Config
from katara.kb import KnowledgeBase
from katara.metrics import pattern_scores
from katara.patterns import Pattern, build_patterns, discover_candidates
from katara.pipeline import run_all
from katara.repair import build_instance_graphs
from katara.synth import Table, build_world, make_kb, make_table
from katara.validation import PatternBelief


class KBTests(unittest.TestCase):
    def test_lookup_enrichment_copy(self):
        kb = KnowledgeBase()
        kb.add_type("Rome", "City")
        kb.add_fact("Italy", "hasCapital", "Rome")
        self.assertTrue(kb.has_fact("Italy", "hasCapital", "Rome"))
        self.assertIn("hasCapital", kb.relations_between("Italy", "Rome"))
        c = kb.copy()
        c.enrich_fact("Spain", "hasCapital", "Madrid")
        self.assertFalse(kb.has_fact("Spain", "hasCapital", "Madrid"))
        self.assertEqual(c.enriched, [("Spain", "hasCapital", "Madrid")])
        self.assertFalse(c.add_fact("Spain", "hasCapital", "Madrid"))

    def test_hierarchy_and_coherence(self):
        cfg = Config()
        kb = make_kb(build_world(cfg), cfg)
        self.assertEqual(kb.steps_up("Capital", "Capital"), 0)
        self.assertEqual(kb.steps_up("Capital", "City"), 1)
        self.assertEqual(kb.steps_up("Capital", "Place"), 2)
        self.assertIsNone(kb.steps_up("City", "Capital"))
        # paper's intuition: Capital is more coherent with hasCapital than City is
        self.assertGreater(kb.coherence("Capital", "hasCapital", "obj"),
                           kb.coherence("City", "hasCapital", "obj"))


class DataTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config()
        self.world = build_world(self.cfg)
        self.kb = make_kb(self.world, self.cfg)

    def test_kb_incomplete_types_complete(self):
        self.assertLess(self.kb.n_facts, self.world.kb.n_facts)
        self.assertEqual(self.kb.n_entities, self.world.kb.n_entities)

    def test_errors_injected(self):
        t = make_table(self.world, "countries", self.cfg)
        self.assertEqual(len(t.errors), 10)
        for (r, c) in t.errors:
            self.assertNotEqual(t.rows[r][c], t.clean_rows[r][c])


class PatternTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config()
        self.world = build_world(self.cfg)
        self.kb = make_kb(self.world, self.cfg)

    def test_truth_in_candidates(self):
        for name in ("countries", "players"):
            t = make_table(self.world, name, self.cfg)
            cands = discover_candidates(t, self.kb, self.cfg)
            for var, val in t.truth_pattern.assign().items():
                self.assertIn(val, [c[0] for c in cands[var]], f"{name} {var}")

    def test_probabilities_and_pruning(self):
        t = make_table(self.world, "countries", self.cfg)
        cands = discover_candidates(t, self.kb, self.cfg)
        b = PatternBelief(build_patterns(cands, self.kb, 20))
        self.assertAlmostEqual(sum(b.probs), 1.0)
        var = max(b.variables(), key=lambda v: (b.entropy(v), v))
        answer = sorted(b.marginal(var))[0]
        b.prune(var, answer)
        self.assertEqual(set(b.marginal(var)), {answer})
        self.assertAlmostEqual(sum(b.probs), 1.0)

    def test_partial_credit(self):
        t = Pattern.from_dict({("t", 0): "Capital"})
        p = Pattern.from_dict({("t", 0): "City"})        # super-type, 1 step -> 0.5
        self.assertEqual(pattern_scores(p, t, self.kb), (0.5, 0.5))
        self.assertEqual(pattern_scores(t, t, self.kb), (1.0, 1.0))


class RepairTests(unittest.TestCase):
    def test_instance_graphs(self):
        kb = KnowledgeBase()
        for c in ("Italy", "Spain"):
            kb.add_type(c, "Country")
        for cap in ("Rome", "Madrid"):
            kb.add_type(cap, "Capital")
        kb.add_fact("Italy", "hasCapital", "Rome")
        kb.add_fact("Spain", "hasCapital", "Madrid")
        p = Pattern.from_dict({("t", 0): "Country", ("t", 1): "Capital", ("e", 0, 1): (0, 1, "hasCapital")})
        self.assertEqual(sorted(build_instance_graphs(p, kb)), [("Italy", "Rome"), ("Spain", "Madrid")])


class DisclosureTests(unittest.TestCase):
    def _table(self):
        rows = [["alice", "x", "red"], ["bob", "y", "blue"], ["carl", "z", "red"]]
        return Table("t", ["id", "mid", "secret"], rows, [r[:] for r in rows], {}, None, 0, [2])

    def test_attack_reads_direct_link(self):
        t = self._table()
        log = [{"kind": "fact", "workers": [0], "cells": [(0, 0), (0, 2)]}]   # alice+secret together
        m = disclosure.view_metrics(t, log)
        self.assertAlmostEqual(m["recovery"], 1 / 3)
        self.assertAlmostEqual(m["precision"], 1.0)

    def test_attack_chains_links(self):
        t = self._table()
        log = [{"kind": "fact", "workers": [0], "cells": [(1, 0), (1, 1)]},      # bob-y
               {"kind": "fact", "workers": [0], "cells": [(1, 1), (1, 2)]}]      # y-blue
        m = disclosure.view_metrics(t, log)
        self.assertAlmostEqual(m["recovery"], 1 / 3)       # bob -> y -> blue
        self.assertAlmostEqual(m["direct"], 0.0)            # but not directly

    def test_nothing_seen_means_no_inference(self):
        m = disclosure.view_metrics(self._table(), [])
        self.assertEqual(m["recovery"], 0.0)
        self.assertEqual(m["cells_frac"], 0.0)

    def test_minimal_context_shows_fewer_cells(self):
        a = run_all(Config(context_mode="all"))
        b = run_all(Config(context_mode="minimal"))
        for x, y in zip(a, b):
            self.assertGreater(x["disclosure"]["platform"]["cells_frac"],
                               y["disclosure"]["platform"]["cells_frac"])

    def test_platform_sees_at_least_as_much_as_any_worker(self):
        for r in run_all(Config()):
            d = r["disclosure"]
            self.assertGreaterEqual(d["platform"]["cells_frac"], d["worker_worst"]["cells_frac"])
            self.assertGreaterEqual(d["worker_worst"]["recovery"], d["worker_mean"]["recovery"])


class EndToEndTests(unittest.TestCase):
    def test_quality_and_enrichment(self):
        for r in run_all(Config()):
            self.assertGreaterEqual(r["after_pr"][0], 0.99)
            self.assertGreaterEqual(r["detection"][1], 0.8)
            self.assertGreater(r["kb_facts_added"], 0)
            self.assertGreaterEqual(r["support_pr"][0], 0.0)
            self.assertGreater(r["before_pr"][0], r["support_pr"][0])   # tf-idf+coherence beats support

    def test_better_kb_needs_fewer_annotation_questions(self):
        full = run_all(Config(kb_coverage=1.0))
        part = run_all(Config(kb_coverage=0.8))
        self.assertLess(sum(r["fact_q"] for r in full), sum(r["fact_q"] for r in part))

    def test_reproducible(self):
        a, b = run_all(Config()), run_all(Config())
        self.assertEqual([x["detection"] for x in a], [x["detection"] for x in b])


if __name__ == "__main__":
    unittest.main()
