#!/usr/bin/env python3
"""Demo web app: an owner console and a crowd-worker page. Standard library only.

    python demo/server.py                 # then open http://127.0.0.1:8000/owner and /worker
    python demo/server.py --port 8080 --open
"""
import argparse
import json
import mimetypes
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from katara import demo_backend as B            # noqa: E402
from katara.synth import build_world, make_kb, make_table   # noqa: E402

STATIC = os.path.join(HERE, "static")
JOBS = B.JobManager()
PAGES = {"/": "index.html", "/owner": "owner.html", "/worker": "worker.html"}
_INFO = {}


def dataset_info(name):
    if name not in B.DATASETS:
        raise ValueError(f"unknown dataset '{name}'")
    if name not in _INFO:
        d = B.DATASETS[name]
        cfg = B.make_cfg(name, d["default_sensitive"])
        t = make_table(build_world(cfg), name, cfg)
        _INFO[name] = {"name": name, "label": d["label"], "note": d["note"], "columns": t.columns, "identity": t.identity_col,
                       "default_sensitive": d["default_sensitive"], "sample": t.rows[:5]}
    return _INFO[name]


def parse_sens(body, name):
    ncols = len(dataset_info(name)["columns"])
    sens = [int(x) for x in body.get("sensitive", [])]
    if any(not 0 <= c < ncols for c in sens):
        raise ValueError("sensitive column out of range")
    return sens


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):            # keep the terminal quiet
        pass

    def _send(self, code, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in PAGES:
                return self._file(PAGES[u.path])
            if u.path.startswith("/static/"):
                return self._file(u.path[len("/static/"):])
            if u.path == "/api/datasets":
                return self._send(200, [{"name": k, "label": v["label"]} for k, v in B.DATASETS.items()])
            if u.path == "/api/dataset":
                return self._send(200, dataset_info(q.get("name", "patients")))
            if u.path == "/api/job/status":
                return self._send(200, JOBS.status())
            if u.path == "/api/worker/next":
                return self._worker_next(int(q.get("worker", 0)))
            self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(400, {"error": f"{type(e).__name__}: {e}"})

    def do_POST(self):
        try:
            body, path = self._body(), urlparse(self.path).path
            if path == "/api/preview":
                name = body["dataset"]
                return self._send(200, B.preview(name, parse_sens(body, name), body.get("controls") or {}))
            if path == "/api/job/start":
                name = body["dataset"]
                return self._send(200, JOBS.start(name, parse_sens(body, name), body.get("controls") or {}, int(body.get("human_votes", 1))))
            if path == "/api/job/fastforward":
                JOBS.fast_forward()
                return self._send(200, JOBS.status())
            if path == "/api/job/cancel":
                JOBS.cancel()
                return self._send(200, JOBS.status())
            if path == "/api/worker/answer":
                c = JOBS.crowd()
                if c is None:
                    return self._send(200, {"ok": False, "message": "No job is running."})
                ok, msg = c.submit(int(body["worker"]), int(body["task"]), int(body["answer"]))
                return self._send(200, {"ok": ok, "message": msg})
            self._send(404, {"error": "not found"})
        except Exception as e:
            self._send(400, {"error": f"{type(e).__name__}: {e}"})

    def _worker_next(self, worker):
        c = JOBS.crowd()
        state = (JOBS.job or {}).get("state", "idle")
        if c is None or state != "running":
            msg = "The job has finished. Thank you." if state == "done" else "No job is running yet. Ask the data owner to start one."
            return self._send(200, {"task": None, "message": msg, "state": state, "stats": None})
        task, msg = c.next_for(worker)
        return self._send(200, {"task": task, "message": msg, "state": state, "stats": c.worker_stats(worker), "pool": c.pool_size})

    def _file(self, name):
        path = os.path.normpath(os.path.join(STATIC, name))
        if not path.startswith(STATIC) or not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as f:
            data = f.read()
        self._send(200, data, ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype.endswith("javascript") else ""))


def make_server(port=8000, host="127.0.0.1"):
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to let other computers on your network join as workers (no login: demo data only)")
    ap.add_argument("--open", action="store_true", help="open the owner page in a browser")
    a = ap.parse_args()
    srv = make_server(a.port, a.host)
    url = f"http://{'127.0.0.1' if a.host == '0.0.0.0' else a.host}:{a.port}"
    print(f"Owner console : {url}/owner\nWorker page   : {url}/worker\nCtrl+C to stop.")
    if a.host == "0.0.0.0":
        print("Listening on your whole network: workers open  http://<this computer's address>:%d/worker . There is no login, so use demo data only." % a.port)
    if a.open:
        threading.Timer(0.5, lambda: webbrowser.open(url + "/owner")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
