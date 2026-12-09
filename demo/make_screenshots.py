#!/usr/bin/env python3
"""Drive the demo in a real browser and save screenshots for a paper (needs: pip install playwright && playwright install chromium).

    python demo/make_screenshots.py            # writes demo/shots/*.png

It starts the server itself, plays the owner (shows plain vs hidden settings, starts a job) and a worker (answers every
question with the first option), then captures the finished result. The answers are scripted, so this is for figures, not data.
"""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import demo.server as server                                    # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = os.path.join(HERE, "shots"); os.makedirs(OUT, exist_ok=True)
shot = lambda page, name, **kw: page.screenshot(path=os.path.join(OUT, name), **kw)


def main(dataset="patients"):
    srv = server.make_server(0); base = f"http://127.0.0.1:{srv.server_address[1]}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1440, "height": 1000})
        owner = ctx.new_page(); owner.on("pageerror", lambda e: errors.append(str(e)))
        owner.goto(base + "/owner"); owner.select_option("#dataset", dataset)
        owner.wait_for_selector("#chart svg"); time.sleep(1.5)
        shot(owner, f"owner_{dataset}_plain.png")
        owner.check("input[name=ctx][value=mask_sensitive]"); time.sleep(1.5)
        shot(owner, f"owner_{dataset}_hidden.png")
        owner.click("#start"); owner.wait_for_selector(".note", timeout=15000)
        w = ctx.new_page(); w.on("pageerror", lambda e: errors.append(str(e)))
        w.goto(base + "/worker"); w.wait_for_selector(".task", timeout=15000); shot(w, "worker_pattern.png")
        seen_fact = False
        for _ in range(200):
            if owner.query_selector("#job table.rows"):
                break
            if w.query_selector(".yn"):
                if not seen_fact: shot(w, "worker_fact.png"); seen_fact = True
                w.click(".yn button[data-a='0']")
            elif w.query_selector("input[name=a]"):
                w.check("input[name=a][value='0']"); w.click("#go")
            time.sleep(0.5)
        owner.wait_for_selector("#job table.rows", timeout=30000); shot(owner, f"owner_{dataset}_result.png", full_page=True)
        b.close()
    srv.shutdown()
    print("saved to", OUT, "| JS errors:", errors or "none")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "patients")
