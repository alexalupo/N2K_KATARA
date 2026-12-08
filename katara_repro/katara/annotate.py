"""Data annotation (KATARA Sec. 6.1) with an optional disclosure policy.

Step 1: a tuple fully covered by the KB is `kb_validated`.
Step 2: for every type/relationship missing from the KB, ask the crowd a yes/no question.
All yes -> `crowd_validated`; any no -> `erroneous`. Every yes enriches the KB.

annotation_policy = "skip_sensitive" (project addition): pieces that touch a sensitive
column are never sent to the crowd. A tuple whose only unverified pieces are such pieces is
labelled `partially_verified` (treated as not erroneous), so errors in those pieces go unseen.
That is the price of keeping the cells away from workers.
"""
from collections import Counter
from dataclasses import dataclass, field


@dataclass
class RowAnnotation:
    row_id: int
    label: str
    repairs: list = field(default_factory=list)   # [(tuple_of_values, cost)]


def pieces_of(pattern):
    out = [("t", c, t) for c, t in sorted(pattern.types.items())]
    out += [("e", i, j, rel) for i, j, rel in sorted(pattern.edges)]
    return out


def _cols(piece):
    return [piece[1]] if piece[0] == "t" else [piece[1], piece[2]]


def _covered(piece, row, kb):
    if piece[0] == "t":
        return kb.has_type(row[piece[1]], piece[2])
    return kb.has_fact(row[piece[1]], piece[3], row[piece[2]])


def annotate(table, pattern, kb, crowd, cfg):
    """Returns (annotations, stats); stats counts, per kind (type / rel), pieces validated by
    the kb, by the crowd, found erroneous, or skipped by policy (cf. paper Table 5)."""
    stats = {"type": Counter(), "rel": Counter()}
    out = []
    pieces = pieces_of(pattern)
    sens = set(table.sensitive_cols)
    for rid, row in enumerate(table.rows):
        uncovered = []
        for p in pieces:
            kind = "type" if p[0] == "t" else "rel"
            if _covered(p, row, kb):
                stats[kind]["kb"] += 1
            else:
                uncovered.append(p)
        if not uncovered:
            out.append(RowAnnotation(rid, "kb_validated"))
            continue
        if len(uncovered) == len(pieces) and not cfg.ask_when_no_match:
            for p in uncovered:
                stats["type" if p[0] == "t" else "rel"]["error"] += 1
            out.append(RowAnnotation(rid, "erroneous"))
            continue
        any_no = False
        n_skipped = n_asked = 0
        for p in uncovered:
            kind = "type" if p[0] == "t" else "rel"
            cols = _cols(p)
            is_sens = any(c in sens for c in cols)
            if cfg.annotation_policy == "skip_sensitive" and is_sens:
                stats[kind]["skipped"] += 1
                n_skipped += 1
                continue
            cells = [(rid, c) for c in cols]
            if cfg.budget_mode == "hard" and not crowd.can_place(cells):
                stats[kind]["skipped"] += 1        # per-worker budget exhausted: do not ask
                n_skipped += 1
                continue
            n_asked += 1
            ans = crowd.ask_fact(p, [row[c] for c in cols], cells)
            if ans:
                stats[kind]["crowd"] += 1
                if p[0] == "t":
                    kb.enrich_type(row[p[1]], p[2], sensitive=is_sens)
                else:
                    kb.enrich_fact(row[p[1]], p[3], row[p[2]], sensitive=is_sens)
            else:
                stats[kind]["error"] += 1
                any_no = True
        if any_no:
            label = "erroneous"
        elif n_skipped:
            label = "partially_verified"
        else:
            label = "crowd_validated"
        out.append(RowAnnotation(rid, label))
    return out, stats
