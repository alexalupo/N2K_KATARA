import os
import random
import tempfile
import unittest

from calibrate_llm import wilson
from katara.config import Config
from katara.llm_worker import (BudgetExceeded, CachedClient, LLMCrowd, MockLLM, fact_prompt, parse_choice,
                               parse_yes_no, pattern_prompt)
from katara.pipeline import run_all, run_table
from katara.synth import build_world, make_kb, make_table
from katara.validation import PatternQuestion, render_question
from run_llm_demo import truthful_mock


def real_setup(**kw):
    cfg = Config(world="real", n_rows=30, error_rate=0.1, seed=1, **kw)
    w = build_world(cfg)
    return cfg, w, make_kb(w, cfg), make_table(w, "countries", cfg)


class ParsingTests(unittest.TestCase):
    def test_parse_choice(self):
        self.assertEqual(parse_choice("2", 3), 1)
        self.assertEqual(parse_choice("Option 3 is best", 3), 2)
        self.assertIsNone(parse_choice("4", 3))          # out of range
        self.assertIsNone(parse_choice("0", 3))
        self.assertIsNone(parse_choice("banana", 3))
        self.assertIsNone(parse_choice(None, 3))

    def test_parse_yes_no(self):
        self.assertTrue(parse_yes_no(" yes."))
        self.assertFalse(parse_yes_no("No"))
        self.assertIsNone(parse_yes_no("maybe"))

    def test_wilson(self):
        p, lo, hi = wilson(50, 100)
        self.assertEqual(p, 0.5)
        self.assertLess(lo, 0.5); self.assertGreater(hi, 0.5)
        self.assertTrue(0 <= lo <= hi <= 1)
        self.assertEqual(wilson(0, 0), (0.0, 0.0, 0.0))
        self.assertGreater(wilson(100, 100)[1], 0.9)


class RenderingTests(unittest.TestCase):
    def test_anonymous_headers_hide_column_names(self):
        cfg, w, kb, t = real_setup()
        q = PatternQuestion(("e", 0, 1), [(0, 1, "hasCapital"), (1, 0, "locatedIn")], [0, 1], [0, 1])
        named, anon = render_question(t, q), render_question(t, q, anonymous=True)
        self.assertIn("country", named)
        self.assertNotIn("country", anon)
        self.assertIn("col1", anon)
        self.assertIn(t.rows[0][0], anon)                # the values are still shown
        self.assertIn("hasCapital", pattern_prompt(t, q))
        self.assertIn("YES or NO", fact_prompt(("e", 0, 1, "hasCapital"), ["France", "Paris"]))


class CacheTests(unittest.TestCase):
    def test_cache_hits_persistence_and_cap(self):
        calls = []
        inner = MockLLM(lambda p, w, t, m: calls.append(1) or "1")
        path = os.path.join(tempfile.mkdtemp(), "c.jsonl")
        c = CachedClient(inner, path, max_calls=3, model="m")
        c.complete("a"); c.complete("a"); c.complete("b")           # second "a" is a cache hit
        self.assertEqual((c.calls, c.hits, len(calls)), (2, 1, 2))
        c.complete("a", worker=1)                                    # a different worker is a different key
        self.assertEqual(c.calls, 3)
        with self.assertRaises(BudgetExceeded):                      # the cap counts uncached calls only
            c.complete("c")
        c2 = CachedClient(inner, path, max_calls=0, model="m")      # reload from disk: cached answers are free
        self.assertEqual(c2.complete("a"), "1")
        self.assertEqual(c2.calls, 0)

    def test_cache_key_depends_on_worker_and_temperature(self):
        c = CachedClient(MockLLM(lambda p, w, t, m: str(w)), None, model="m")
        self.assertNotEqual(c.complete("x", worker=0), c.complete("x", worker=1))
        c.complete("x", worker=0, temperature=0.1)
        self.assertEqual(c.calls, 3)


class LLMCrowdTests(unittest.TestCase):
    def _run(self, fn, **kw):
        cfg, w, kb, t = real_setup(**kw)
        client = CachedClient(MockLLM(fn), None, model="mock")
        rng = random.Random(3)
        crowd = LLMCrowd(w, t.truth_pattern, cfg.workers, rng, t, client, pool_size=cfg.pool_size, sens_cols=t.sensitive_cols)
        return run_table(t, w, kb.copy(), cfg, rng, crowd=crowd), crowd, client

    def test_truthful_llm_gives_a_good_run_and_exact_call_count(self):
        r, crowd, client = self._run(truthful_mock(flip=0.0))
        self.assertEqual(r["after_pr"], (1.0, 1.0))
        self.assertGreaterEqual(r["detection"][1], 0.99)
        self.assertEqual(crowd.calls, 3 * (r["pattern_q"] + r["fact_q"]))
        self.assertEqual(crowd.invalid, 0)

    def test_garbage_replies_are_counted_not_fatal(self):
        r, crowd, _ = self._run(lambda p, w, t, m: "I am not sure")
        self.assertGreater(crowd.invalid, 0)
        self.assertEqual(crowd.invalid, crowd.calls)
        self.assertIn("labels", r)

    def test_logging_and_assignment_are_inherited(self):
        r, crowd, _ = self._run(truthful_mock(0.0))
        self.assertTrue(all(len(e["workers"]) == 3 for e in r["question_log"]))
        self.assertGreater(r["disclosure"]["platform"]["cells_frac"], 0)


class CalibratedAccuracyTests(unittest.TestCase):
    def test_context_accuracy_overrides_assumed_accuracy(self):
        bad, good = [], []
        for s in range(1, 9):
            bad += [r["after_pr"][0] for r in run_all(Config(seed=s, q=1, context_accuracy={"all": 0.0}))]
            good += [r["after_pr"][0] for r in run_all(Config(seed=s, q=1, context_accuracy={"all": 1.0}))]
        self.assertEqual(sum(good) / len(good), 1.0)
        self.assertLess(sum(bad) / len(bad), 0.9)

    def test_unlisted_context_falls_back_to_assumed_accuracy(self):
        a = run_all(Config(seed=2, context_accuracy={"minimal": 0.0}))                    # context_mode "all" not listed
        b = run_all(Config(seed=2))
        self.assertEqual([x["after_pr"] for x in a], [x["after_pr"] for x in b])


class RealWorldTests(unittest.TestCase):
    def test_real_world_facts_and_scope(self):
        cfg, w, kb, t = real_setup()
        self.assertTrue(w.kb.has_fact("France", "hasCapital", "Paris"))
        self.assertTrue(w.kb.has_type("Paris", "Capital"))
        self.assertTrue(w.kb.has_type("Marseille", "City") and not w.kb.has_type("Marseille", "Capital"))
        with self.assertRaises(ValueError):
            make_table(w, "players", cfg)


if __name__ == "__main__":
    unittest.main()
