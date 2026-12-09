import random
import unittest

from katara import disclosure
from katara import attacks
from katara.config import Config
from katara.kb import KnowledgeBase
from katara.patterns import Pattern
from katara.pipeline import run_all
from katara.synth import Table


def table(rows, cols, sens, ident=0):
    return Table("t", cols, rows, [r[:] for r in rows], {}, None, ident, sens)


class AttackTests(unittest.TestCase):
    def test_deep_linkage_follows_chains_the_weak_attack_cannot(self):
        rows = [["p", "a1", "b1", "c1", "S"], ["q", "a2", "b2", "c2", "T"], ["r", "a3", "b3", "c3", "S"]]
        t = table(rows, ["id", "a", "b", "c", "secret"], [4])
        log = [{"kind": "fact", "workers": [0], "cells": [(1, i), (1, i + 1)]} for i in range(4)]   # id-a-b-c-secret
        weak = disclosure.view_metrics(t, log)["combined"]              # depth 3: cannot reach the secret
        deep = attacks.accuracy(t, log, "L1")
        self.assertAlmostEqual(weak, 2 / 3)                              # row q wrong, others get the mode
        self.assertAlmostEqual(deep, 1.0)

    def test_kb_inference_through_a_visible_correlated_column(self):
        """The sensitive cell is never shown, but a visible city plus public KB reveals it."""
        rows = [["p", "Rome", "Italy"], ["q", "Paris", "France"], ["r", "Lyon", "France"]]
        t = table(rows, ["id", "city", "country"], [2])
        kb = KnowledgeBase()
        for c, k in (("Rome", "Italy"), ("Paris", "France"), ("Lyon", "France")):
            kb.add_fact(c, "locatedIn", k)
        pat = Pattern.from_dict({("e", 1, 2): (1, 2, "locatedIn")})
        log = [{"kind": "pattern", "workers": [0], "cells": [(0, 0), (0, 1)]}]    # id + city, no country
        k0 = attacks.accuracy(t, [], "K0", kb, pat)
        k1 = attacks.accuracy(t, log, "K1", kb, pat)
        self.assertAlmostEqual(k0, 2 / 3)       # no path from the identity: falls back to the mode
        self.assertAlmostEqual(k1, 1.0)         # but p's city betrays the country
        self.assertNotIn(2, {c for (_, c) in log[0]["cells"]})

    def test_kb_only_adversary_uses_identity_facts(self):
        t = table([["p", "Italy"], ["q", "France"], ["r", "France"]], ["id", "country"], [1])
        kb = KnowledgeBase(); kb.add_fact("p", "nationality", "Italy")
        pat = Pattern.from_dict({("e", 0, 1): (0, 1, "nationality")})
        self.assertAlmostEqual(attacks.accuracy(t, [], "K0", kb, pat), 1.0)
        self.assertAlmostEqual(attacks.accuracy(t, [], "K0", KnowledgeBase(), pat), 2 / 3)

    def test_public_only_kb_drops_facts_about_individuals_only(self):
        t = table([["p", "Rome", "Italy"]], ["id", "city", "country"], [2])
        kb = KnowledgeBase()
        kb.add_fact("p", "nationality", "Italy")
        kb.add_fact("Rome", "locatedIn", "Italy")
        pub = attacks.public_only_kb(kb, t)
        self.assertFalse(pub.has_fact("p", "nationality", "Italy"))
        self.assertTrue(pub.has_fact("Rome", "locatedIn", "Italy"))

    def test_collusion_view_grows(self):
        for r in run_all(Config()):
            log = r["question_log"]
            small = attacks.entries_for(log, [0])
            big = attacks.entries_for(log, [0, 1, 2, 3, 4])
            self.assertLessEqual(len(small), len(big))
            self.assertEqual(len(attacks.entries_for(log, range(r["_pool_size"]))), len(log))

    def test_inference_aware_adversary_is_never_worse_than_kb_only_on_average(self):
        k0s, k1s = [], []
        for seed in range(1, 6):
            for r in run_all(Config(seed=seed)):
                t, kb, log = r["_table"], r["_public_kb"], r["question_log"]
                k0s.append(attacks.accuracy(t, [], "K0", kb, t.truth_pattern, random.Random(1)))
                k1s.append(attacks.accuracy(t, log, "K1", kb, t.truth_pattern, random.Random(1)))
        self.assertGreaterEqual(sum(k1s) / len(k1s), sum(k0s) / len(k0s) - 0.01)


if __name__ == "__main__":
    unittest.main()
