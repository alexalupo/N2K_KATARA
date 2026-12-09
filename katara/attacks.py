"""Stronger adversaries for the stress test (project work; not in the KATARA paper).

All adversaries try to recover each row's sensitive value from the cells they were shown.
`disclosure.view_metrics` is the original weak linkage attack (depth 3, guess only when a
single sensitive value is nearest). Added here:

  L1  deep linkage    walks the link graph up to depth 6, and when several sensitive values
                      are equally near it votes by number of shortest paths (random tie-break)
  K0  KB-only         knows every identity (e.g. a public roster) and the public KB, and never
                      looks at a question. Its accuracy says how much of the sensitive
                      attribute is already derivable without the questions.
  K1  inference-aware K0's knowledge PLUS the questions: the link graph, and any cell shown
                      together with the identity (even a non-sensitive one) is pushed through
                      the public KB along the table's schema toward the sensitive column.
                      This is the attack that sees through "we only hid the sensitive column".

Every adversary falls back to the most common value when it has no guess, so each accuracy is
at least blind-guess level. `K1 - K0` is the leakage attributable to the questions themselves.
Collusion: a group's view is the union of the questions routed to its members.
"""
import random
from collections import Counter, defaultdict, deque

from .disclosure import _graph


def entries_for(log, group):
    g = set(group)
    return [e for e in log if g & set(e["workers"])]


def _bfs(adj, start, max_depth):
    dist, paths = {start: 0}, {start: 1}
    q = deque([start])
    while q:
        u = q.popleft()
        if dist[u] >= max_depth:
            continue
        for v in adj.get(u, ()):
            if v not in dist:
                dist[v] = dist[u] + 1
                paths[v] = paths[u]
                q.append(v)
            elif dist[v] == dist[u] + 1:
                paths[v] += paths[u]
    return dist, paths


def _nearest_in_col(dist, paths, col):
    cand = {n: d for n, d in dist.items() if n[0] == col and d > 0}
    if not cand:
        return {}, None
    d = min(cand.values())
    return {n[1]: paths[n] for n, dd in cand.items() if dd == d}, d


def kb_path_values(kb, pattern, start_col, start_val, target_col):
    """Follow the shortest schema path start_col -> target_col through KB facts; return the
    set of values reached (empty if the schema has no path or the KB runs out of facts)."""
    nbr = defaultdict(list)
    for i, j, rel in pattern.edges:
        nbr[i].append((j, rel, True))
        nbr[j].append((i, rel, False))
    prev, q = {start_col: None}, deque([start_col])
    while q:
        c = q.popleft()
        if c == target_col:
            break
        for n, rel, fw in nbr[c]:
            if n not in prev:
                prev[n] = (c, rel, fw)
                q.append(n)
    if target_col not in prev or start_col == target_col:
        return set()
    steps, c = [], target_col
    while prev[c] is not None:
        p, rel, fw = prev[c]
        steps.append((rel, fw))
        c = p
    vals = {start_val}
    for rel, fw in reversed(steps):
        nxt = set()
        for v in vals:
            nxt |= set(kb.objects(v, rel) if fw else kb.subjects(v, rel))
        vals = nxt
        if not vals:
            return set()
    return vals


def _modes(table):
    return {s: Counter(r[s] for r in table.clean_rows).most_common(1)[0][0] for s in table.sensitive_cols}


def _pick(votes, rng):
    top = max(votes.values())
    return rng.choice(sorted(v for v, c in votes.items() if c == top))


def accuracy(table, entries, kind, kb=None, pattern=None, rng=None, max_depth=6):
    """Fraction of (row, sensitive column) targets guessed correctly by adversary `kind`
    in {"L1", "K0", "K1"}; falls back to the most common value when it has no guess."""
    rng = rng or random.Random(0)
    adj, seen = _graph(entries, table) if entries else ({}, set())
    modes = _modes(table)
    idc = table.identity_col
    correct = total = 0
    for r in range(len(table.rows)):
        ident = (idc, table.rows[r][idc])
        dist = paths = None
        if kind in ("L1", "K1") and ident in seen:
            dist, paths = _bfs(adj, ident, max_depth)
        for s in table.sensitive_cols:
            votes = Counter()
            if kind in ("K0", "K1"):
                vs = kb_path_values(kb, pattern, idc, ident[1], s)
                for v in vs:
                    votes[v] += 1 / len(vs)
            if dist is not None:
                cand, d = _nearest_in_col(dist, paths, s)
                tot = sum(cand.values()) or 1
                for v, n in cand.items():
                    votes[v] += (10 if d == 1 else 1) * n / tot
                if kind == "K1":                       # push directly co-shown cells through the KB
                    for node, dd in dist.items():
                        if dd == 1 and node[0] not in table.sensitive_cols:
                            vs = kb_path_values(kb, pattern, node[0], node[1], s)
                            for v in vs:
                                votes[v] += 1 / len(vs)
            guess = _pick(votes, rng) if votes else modes[s]
            correct += guess == table.clean_rows[r][s]
            total += 1
    return correct / total if total else 0.0


def collusion_groups(pool_size, k, n_samples, rng):
    if k >= pool_size:
        return [list(range(pool_size))]
    return [rng.sample(range(pool_size), k) for _ in range(n_samples)]


def public_only_kb(kb, table):
    """What an outsider can know when the table is about PRIVATE individuals: the KB minus every
    fact whose subject is one of the table's identity entities. General world knowledge
    (e.g. which city is in which country) stays; facts about the individuals themselves go."""
    from .kb import KnowledgeBase
    idc = table.identity_col
    private = {r[idc] for r in table.rows} | {r[idc] for r in table.clean_rows}
    out = KnowledgeBase()
    out.superclass = dict(kb.superclass)
    for e, ts in kb._types.items():
        for t in ts:
            out.add_type(e, t)
    for (s, rel), objs in kb._spo.items():
        if s in private:
            continue
        for o in objs:
            out.add_fact(s, rel, o)
    return out
