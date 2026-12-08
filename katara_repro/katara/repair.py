"""Top-k repairs (KATARA Sec. 6.2, Algorithm 4).

An *instance graph* is an assignment of KB entities to the pattern's columns that
satisfies every type and edge of the pattern. Inverted lists map (column, value)
to the graphs containing it. For an erroneous tuple, candidate graphs are those
sharing at least one value with it; repair cost = number of cells that change;
the k cheapest graphs are the possible repairs.
"""
from collections import defaultdict


def build_instance_graphs(pattern, kb):
    cols = pattern.columns
    types = pattern.types
    edges = pattern.edges
    if not cols:
        return []
    degree = {c: sum(1 for i, j, _ in edges if c in (i, j)) for c in cols}
    order = [max(cols, key=lambda c: (degree[c], -c))]
    while len(order) < len(cols):
        placed = set(order)
        frontier = [c for c in cols if c not in placed and
                    any((i == c and j in placed) or (j == c and i in placed) for i, j, _ in edges)]
        order.append(frontier[0] if frontier else [c for c in cols if c not in placed][0])

    graphs = []

    def rec(idx, assign):
        if idx == len(order):
            graphs.append(tuple(assign[c] for c in cols))
            return
        c = order[idx]
        cands = None
        for i, j, rel in edges:
            if j == c and i in assign:
                s = kb.objects(assign[i], rel)
            elif i == c and j in assign:
                s = kb.subjects(assign[j], rel)
            else:
                continue
            cands = set(s) if cands is None else cands & s
        if cands is None:
            cands = set(kb.entities_of_type(types[c])) if c in types else set()
        for cand in sorted(cands):
            if c in types and not kb.has_type(cand, types[c]):
                continue
            assign[c] = cand
            rec(idx + 1, assign)
            del assign[c]

    rec(0, {})
    return graphs


def add_repairs(table, pattern, kb, annotations, k, max_cost=None):
    cols = pattern.columns
    graphs = build_instance_graphs(pattern, kb)
    inv = defaultdict(set)
    for gi, g in enumerate(graphs):
        for pos, v in enumerate(g):
            inv[(pos, v)].add(gi)
    for a in annotations:
        if a.label != "erroneous":
            continue
        row = table.rows[a.row_id]
        overlap = defaultdict(int)
        for pos, c in enumerate(cols):
            for gi in inv.get((pos, row[c]), ()):
                overlap[gi] += 1
        ranked = sorted(overlap, key=lambda gi: (-overlap[gi], graphs[gi]))
        a.repairs = [(graphs[gi], len(cols) - overlap[gi]) for gi in ranked
                     if 0 < len(cols) - overlap[gi] <= (max_cost or len(cols))][:k]
    return len(graphs)
