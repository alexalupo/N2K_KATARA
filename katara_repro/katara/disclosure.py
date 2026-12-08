"""Disclosure metric and reconstruction attack (NOT part of KATARA; this is the
project's contribution).

Threat model: an honest-but-curious party sees every question routed to it (the
exact cells shown). Three adversary views:
  * worker (mean / worst): one worker's questions only
  * platform: all questions pooled (equivalent to full collusion)

Metrics for a view:
  cells_frac     fraction of all table cells the adversary saw
  sens_frac      fraction of sensitive-column cells seen
  recovery       fraction of rows whose sensitive value is correctly inferred
  precision      correct / attempted guesses
  direct         recovery counting only guesses read straight off one question
  combined       accuracy of the adversary overall: inferred value where it has one,
                 otherwise the most common sensitive value (so it is never worse than blind)
Baseline: `blind` = accuracy of always guessing the most common sensitive value.
The leakage attributable to the questions is `combined - blind`.

Attack (linkage): cells shown together in one question are linked. From each row's
identity value the adversary walks the link graph (up to depth 3) and, if exactly
one value of the sensitive column is nearest, guesses it. This is a simple
heuristic adversary, so recovery is a LOWER bound on what a smarter one could learn.
"""
from collections import Counter, defaultdict, deque


def _graph(entries, table):
    adj = defaultdict(set)
    seen_nodes = set()
    for e in entries:
        by_row = defaultdict(list)
        for (r, c) in e["cells"]:
            by_row[r].append(c)
            seen_nodes.add((c, table.rows[r][c]))
        for r, cols in by_row.items():
            nodes = [(c, table.rows[r][c]) for c in cols]
            for a in nodes:
                for b in nodes:
                    if a[0] != b[0]:
                        adj[a].add(b)
    return adj, seen_nodes


def _nearest(adj, start, target_col, max_depth):
    dist = {start: 0}
    q = deque([start])
    found, found_d = [], None
    while q:
        u = q.popleft()
        if found_d is not None and dist[u] >= found_d:
            break
        if dist[u] >= max_depth:
            continue
        for v in adj.get(u, ()):
            if v in dist:
                continue
            dist[v] = dist[u] + 1
            if v[0] == target_col:
                found.append(v)
                found_d = dist[v]
            q.append(v)
    return found, found_d


def view_metrics(table, entries, max_depth=3):
    n_rows, n_cols = len(table.rows), len(table.columns)
    sens = table.sensitive_cols
    cells = set()
    for e in entries:
        cells.update(e["cells"])
    sens_cells = {(r, c) for (r, c) in cells if c in sens}
    adj, seen_nodes = _graph(entries, table)
    modes = {s: Counter(x[s] for x in table.clean_rows).most_common(1)[0][0] for s in sens}
    attempted = correct = direct = fallback_correct = 0
    for r in range(n_rows):
        start = (table.identity_col, table.rows[r][table.identity_col])
        for s in sens:
            guess = None
            if start in seen_nodes:
                found, d = _nearest(adj, start, s, max_depth)
                if len(found) == 1:
                    guess = found[0][1]
                    attempted += 1
                    if guess == table.clean_rows[r][s]:
                        correct += 1
                        if d == 1:
                            direct += 1
            if guess is None and modes[s] == table.clean_rows[r][s]:
                fallback_correct += 1
    n_targets = n_rows * len(sens)
    return {
        "cells_frac": len(cells) / (n_rows * n_cols),
        "sens_frac": len(sens_cells) / n_targets if n_targets else 0.0,
        "recovery": correct / n_targets if n_targets else 0.0,
        "precision": correct / attempted if attempted else 0.0,
        "direct": direct / n_targets if n_targets else 0.0,
        "combined": (correct + fallback_correct) / n_targets if n_targets else 0.0,
    }


def blind_baseline(table):
    rates = []
    for s in table.sensitive_cols:
        col = Counter(r[s] for r in table.clean_rows)
        rates.append(col.most_common(1)[0][1] / len(table.clean_rows))
    return sum(rates) / len(rates) if rates else 0.0


def analyse(table, log, pool_size):
    per = defaultdict(list)
    for e in log:
        for w in e["workers"]:
            per[w].append(e)
    worker_res = [view_metrics(table, per.get(w, [])) for w in range(pool_size)]
    mean = {k: sum(r[k] for r in worker_res) / len(worker_res) for k in worker_res[0]}
    worst = max(worker_res, key=lambda r: (r["recovery"], r["cells_frac"]))
    return {"worker_mean": mean, "worker_worst": worst,
            "platform": view_metrics(table, log), "blind": blind_baseline(table)}
