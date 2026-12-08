import http.client
import json
import os
import random
import sys
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "demo"))

from katara import demo_backend as B
from katara.config import Config
from katara.human_crowd import HumanCrowd, JobCancelled
from katara.pipeline import run_table
from katara.synth import build_world, make_kb, make_table


def setup(**kw):
    cfg = Config(world="real", n_rows=30, error_rate=0.1, seed=1, q=2, **kw)
    w = build_world(cfg)
    return cfg, w, make_kb(w, cfg), make_table(w, "patients", cfg)


def crowd_for(cfg, w, t, **kw):
    return HumanCrowd(w, t.truth_pattern, cfg.accuracy, cfg.workers, random.Random(5), t, pool_size=6,
                      sens_cols=t.sensitive_cols, **kw)


class PatientsTable(unittest.TestCase):
    def test_shape_and_errors(self):
        cfg, w, kb, t = setup()
        self.assertEqual(t.columns, ["patient", "city", "country", "diagnosis"])
        self.assertEqual(t.sensitive_cols, [3])
        self.assertEqual(len(t.rows), 30)
        self.assertTrue(all(c in (1, 2) for (_r, c) in t.errors), "errors only where a KB can check")
        for (r, c) in t.errors:
            self.assertNotEqual(t.rows[r][c], t.clean_rows[r][c])
        self.assertTrue(w.kb.has_fact("Prague", "locatedIn", "Czechia"))

    def test_needs_the_real_world(self):
        cfg = Config(world="synthetic")
        with self.assertRaises(ValueError):
            make_table(build_world(cfg), "patients", cfg)

    def test_owner_chosen_sensitive_columns_override(self):
        cfg = Config(world="real", n_rows=30, sensitive_cols=(2, 3))
        self.assertEqual(make_table(build_world(cfg), "patients", cfg).sensitive_cols, [2, 3])


class HumanCrowdTests(unittest.TestCase):
    def _run(self, crowd, cfg, w, kb, t, person=None, timeout=40):
        res, stop = {}, threading.Event()
        if person:
            threading.Thread(target=person, args=(stop,), daemon=True).start()
        th = threading.Thread(target=lambda: res.update(r=run_table(t, w, kb.copy(), cfg, random.Random(5), crowd=crowd)), daemon=True)
        th.start(); th.join(timeout); stop.set()
        return res.get("r")

    def test_a_person_can_drive_a_whole_job(self):
        cfg, w, kb, t = setup()
        crowd = crowd_for(cfg, w, t, human_votes=1, task_timeout=30)
        def person(stop):
            while not stop.is_set():
                task, _ = crowd.next_for(0)
                if task:
                    crowd.submit(0, task["id"], 0)
                time.sleep(0.005)
        r = self._run(crowd, cfg, w, kb, t, person)
        self.assertIsNotNone(r)
        self.assertGreater(crowd.answered[0], 5)
        self.assertTrue(any(e.get("humans") == 1 for e in crowd.log))
        self.assertTrue(all(len(e["workers"]) == 3 for e in crowd.log))
        self.assertGreater(r["disclosure"]["platform"]["cells_frac"], 0)

    def test_exposure_is_counted_when_shown_not_when_answered(self):
        cfg, w, kb, t = setup()
        crowd = crowd_for(cfg, w, t, human_votes=1, task_timeout=30)
        got = {}
        def person(stop):
            while not stop.is_set():
                task, _ = crowd.next_for(2)          # looks at a task but never answers
                if task and "seen" not in got:
                    got["seen"] = len(crowd.seen_sens[2])
                    crowd.fast_forward()
                time.sleep(0.005)
        self._run(crowd, cfg, w, kb, t, person)
        self.assertEqual(got["seen"], 5, "five rows of the diagnosis column were on screen")
        self.assertEqual(crowd.answered.get(2, 0), 0)

    def test_hard_budget_stops_a_task_being_shown(self):
        cfg, w, kb, t = setup()
        crowd = crowd_for(cfg, w, t, human_votes=1, task_timeout=30, assignment="balanced", budget=3, hard_budget=True)
        seen = {}
        def person(stop):
            while not stop.is_set():
                task, msg = crowd.next_for(0)
                if "limit" in msg and "msg" not in seen:
                    seen["msg"] = msg; seen["cells"] = len(crowd.seen_sens[0]); crowd.fast_forward()
                time.sleep(0.005)
        self._run(crowd, cfg, w, kb, t, person)
        self.assertIn("limit", seen["msg"])
        self.assertLessEqual(seen["cells"], 3)

    def test_a_worker_cannot_answer_twice_or_a_stale_task(self):
        cfg, w, kb, t = setup()
        crowd = crowd_for(cfg, w, t, human_votes=2, task_timeout=30)
        log = {}
        def person(stop):
            while not stop.is_set():
                task, _ = crowd.next_for(0)
                if task and "first" not in log:
                    log["first"] = crowd.submit(0, task["id"], 0)
                    log["again"] = crowd.submit(0, task["id"], 0)
                    log["stale"] = crowd.submit(0, task["id"] + 99, 0)
                    crowd.fast_forward()
                time.sleep(0.005)
        self._run(crowd, cfg, w, kb, t, person)
        self.assertTrue(log["first"][0]); self.assertFalse(log["again"][0]); self.assertFalse(log["stale"][0])

    def test_cancel_raises_in_the_pipeline(self):
        cfg, w, kb, t = setup()
        crowd = crowd_for(cfg, w, t, human_votes=1, task_timeout=30)
        err = {}
        def run():
            try:
                run_table(t, w, kb.copy(), cfg, random.Random(5), crowd=crowd)
            except JobCancelled:
                err["cancelled"] = True
        th = threading.Thread(target=run, daemon=True); th.start()
        time.sleep(0.4); crowd.cancel(); th.join(5)
        self.assertTrue(err.get("cancelled"))


class BackendTests(unittest.TestCase):
    def test_preview_structure_and_free_privacy_on_patients(self):
        p = B.preview("patients", [3], {"context": "all", "skip": False})
        ids = [x["id"] for x in p["presets"]]
        self.assertEqual(ids, ["plain", "hide", "hide_skip", "needed"])
        plain, hide = p["presets"][0]["metrics"], p["presets"][1]["metrics"]
        self.assertGreater(plain["leak_infer"], 0.3)
        self.assertLess(hide["leak_infer"], 0.05)             # hiding the diagnosis removes the leak
        self.assertGreaterEqual(hide["recall"], plain["recall"] - 0.02)   # at no cost: cleaning never needs it
        wv = p["worker_view"]
        yours_cols = {c["name"]: c["shown"] for c in wv["yours"]["columns"]}
        self.assertTrue(all(c["shown"] for c in wv["plain"]["columns"]))

    def test_hidden_cells_are_not_sent_to_the_browser(self):
        wv = B.worker_view("patients", [3], {"context": "mask_sensitive"})
        idx = [c["name"] for c in wv["yours"]["columns"]].index("diagnosis")
        self.assertFalse(wv["yours"]["columns"][idx]["shown"])
        self.assertTrue(all(row[idx] is None for row in wv["yours"]["rows"]))

    def test_players_shows_a_real_tradeoff(self):
        p = B.preview("players", [3], {"context": "all", "skip": False})
        plain, skip = p["presets"][0]["metrics"], p["presets"][2]["metrics"]
        self.assertLess(skip["recall"], plain["recall"] - 0.1)   # never asking about a column that matters costs recall
        self.assertLess(skip["leak_infer"], plain["leak_infer"])


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import server
        cls.srv = server.make_server(0)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def call(self, method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        r = c.getresponse(); data = r.read(); c.close()
        try:
            return r.status, json.loads(data)
        except ValueError:
            return r.status, data

    def test_pages_and_static_files(self):
        for path in ("/", "/owner", "/worker", "/static/owner.js", "/static/app.css"):
            self.assertEqual(self.call("GET", path)[0], 200, path)
        self.assertEqual(self.call("GET", "/static/../server.py")[0], 404)       # no path traversal
        self.assertEqual(self.call("GET", "/nope")[0], 404)

    def test_datasets_and_validation(self):
        code, ds = self.call("GET", "/api/datasets")
        self.assertEqual({d["name"] for d in ds}, {"patients", "players", "countries"})
        self.assertEqual(self.call("GET", "/api/dataset?name=patients")[1]["identity"], 0)
        self.assertEqual(self.call("GET", "/api/dataset?name=bogus")[0], 400)
        self.assertEqual(self.call("POST", "/api/preview", {"dataset": "patients", "sensitive": [9]})[0], 400)

    def test_a_job_driven_entirely_through_the_api(self):
        self.call("POST", "/api/job/cancel", {})
        code, st = self.call("POST", "/api/job/start", {"dataset": "patients", "sensitive": [3],
                             "controls": {"context": "mask_sensitive", "q": 2}, "human_votes": 1})
        self.assertEqual(st["state"], "running")
        answered, deadline = 0, time.time() + 60
        while time.time() < deadline:
            _, s = self.call("GET", "/api/job/status")
            if s["state"] == "done":
                break
            _, r = self.call("GET", "/api/worker/next?worker=0")
            if r["task"]:
                self.assertEqual(r["task"]["withheld"] if r["task"]["kind"] == "pattern" else 1, 1 if r["task"]["kind"] == "pattern" else 1)
                self.call("POST", "/api/worker/answer", {"worker": 0, "task": r["task"]["id"], "answer": 0}); answered += 1
            time.sleep(0.02)
        self.assertEqual(s["state"], "done", s.get("error"))
        res = s["result"]
        self.assertEqual(len(res["rows"]), 30)
        self.assertGreater(answered, 3)
        self.assertEqual(res["leakage"]["sensitive_cells_seen"], 0)      # the diagnosis was never shown
        _, r = self.call("GET", "/api/worker/next?worker=0")
        self.assertIsNone(r["task"])

    def test_fast_forward_finishes_without_a_person(self):
        self.call("POST", "/api/job/start", {"dataset": "patients", "sensitive": [3], "controls": {"q": 2}, "human_votes": 1})
        self.call("POST", "/api/job/fastforward", {})
        deadline = time.time() + 60
        while time.time() < deadline:
            _, s = self.call("GET", "/api/job/status")
            if s["state"] == "done":
                break
            time.sleep(0.05)
        self.assertEqual(s["state"], "done")
        self.assertEqual(s["result"]["questions"]["human_answers"], 0)

    def test_answer_with_no_job(self):
        self.call("POST", "/api/job/cancel", {})
        code, r = self.call("POST", "/api/worker/answer", {"worker": 0, "task": 1, "answer": 0})
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
