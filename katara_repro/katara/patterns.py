"""Table patterns and pattern discovery (KATARA Sec. 3-4).

Variables:  ("t", col)   -> value is a type name
            ("e", a, b)  -> value is (i, j, rel) with {i, j} == {a, b}, a < b

Scoring follows the paper: a normalised tf-idf score per candidate type /
relationship, plus PMI-based coherence between a relationship and the types of
its two columns; pattern score = sum of all parts; probability = score / sum.
Top-k patterns are found by enumeration (the paper's rank-join returns the same
top-k, just faster).
"""
import itertools
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Pattern:
    items: tuple  # sorted tuple of (variable, value)

    @staticmethod
    def from_dict(d):
        return Pattern(tuple(sorted(d.items())))

    def assign(self):
        return dict(self.items)

    @property
    def types(self):
        return {v[1]: val for v, val in self.items if v[0] == "t"}

    @property
    def edges(self):
        return [val for v, val in self.items if v[0] == "e"]

    @property
    def columns(self):
        cols = set(self.types)
        for i, j, _ in self.edges:
            cols.update((i, j))
        return sorted(cols)

    def __str__(self):
        parts = [f"col{c}:{t}" for c, t in sorted(self.types.items())]
        parts += [f"col{i}-{rel}->col{j}" for i, j, rel in sorted(self.edges)]
        return ", ".join(parts)


def _nonempty(v):
    return v is not None and v != ""


def _log(x):
    return math.log(max(x, 2))


def discover_candidates(table, kb, cfg):
    """Return {variable: [(value, score, coverage), ...]}, best first.

    tf(T, cell)  = 1 / log(#entities of T)            if the cell has type T
    idf(cell)    = log(#types in KB / #types of cell)
    score(T, col) = sum over cells of tf * idf, divided by the best candidate's sum.
    Relationships are scored the same way (paper: "defined similarly").
    """
    cands = {}
    ncols = len(table.columns)

    for c in range(ncols):
        vals = [r[c] for r in table.rows if _nonempty(r[c])]
        if not vals:
            continue
        raw, cnt = {}, {}
        for v in vals:
            ts = kb.types_of(v)
            if not ts:
                continue
            idf = math.log(kb.n_types / len(ts))
            for t in ts:
                raw[t] = raw.get(t, 0.0) + idf / _log(kb.type_size(t))
                cnt[t] = cnt.get(t, 0) + 1
        keep = {t: raw[t] for t in raw if cnt[t] / len(vals) >= cfg.min_support}
        if keep:
            top = max(keep.values()) or 1.0
            lst = [(t, s / top, cnt[t] / len(vals)) for t, s in keep.items()]
            lst.sort(key=lambda x: (-x[1], kb.type_size(x[0]), x[0]))
            cands[("t", c)] = lst[: cfg.top_m]

    for a in range(ncols):
        for b in range(a + 1, ncols):
            rows = [r for r in table.rows if _nonempty(r[a]) and _nonempty(r[b])]
            if not rows:
                continue
            raw, cnt = {}, {}
            for r in rows:
                for (i, j) in ((a, b), (b, a)):
                    rels = kb.relations_between(r[i], r[j])
                    if not rels:
                        continue
                    idf = math.log(max(kb.n_relations, 2) / len(rels))
                    for rel in rels:
                        key = (i, j, rel)
                        raw[key] = raw.get(key, 0.0) + idf / _log(kb.rel_size(rel))
                        cnt[key] = cnt.get(key, 0) + 1
            keep = {k: raw[k] for k in raw if cnt[k] / len(rows) >= cfg.min_support}
            if keep:
                top = max(keep.values()) or 1.0
                lst = [(k, s / top, cnt[k] / len(rows)) for k, s in keep.items()]
                lst.sort(key=lambda x: (-x[1], kb.rel_size(x[0][2]), x[0]))
                cands[("e", a, b)] = lst[: cfg.top_m]
    return cands


def pattern_score(d, cands_score, kb):
    score = sum(cands_score[(v, val)] for v, val in d.items())
    for v, val in d.items():
        if v[0] == "e":
            i, j, rel = val
            if ("t", i) in d:
                score += kb.coherence(d[("t", i)], rel, "sub")
            if ("t", j) in d:
                score += kb.coherence(d[("t", j)], rel, "obj")
    return score


def build_patterns(cands, kb, max_patterns):
    """Enumerate candidate patterns; return top-k [(Pattern, prob)] with prob = score / sum."""
    variables = sorted(cands)
    lookup = {(v, val): s for v in variables for val, s, _ in cands[v]}
    scored = []
    for combo in itertools.product(*[cands[v] for v in variables]):
        d = {v: c[0] for v, c in zip(variables, combo)}
        scored.append((Pattern.from_dict(d), pattern_score(d, lookup, kb)))
    scored.sort(key=lambda x: (-x[1], str(x[0])))
    scored = scored[:max_patterns]
    total = sum(s for _, s in scored) or 1.0
    return [(p, s / total) for p, s in scored]


def support_pattern(cands, kb):
    """Baseline from the paper: pick, per variable, the candidate with the highest
    support (coverage). Ties go to the more general type/relationship, which is the
    behaviour the paper reports for this baseline."""
    d = {}
    for v, lst in cands.items():
        def size(val):
            return kb.type_size(val) if v[0] == "t" else kb.rel_size(val[2])
        d[v] = max(lst, key=lambda x: (x[2], size(x[0])))[0]
    return Pattern.from_dict(d)
