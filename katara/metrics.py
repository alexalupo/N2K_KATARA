"""Metrics, defined as in the paper where it gives a definition."""


def _credit(var, pred, truth, kb):
    if pred == truth:
        return 1.0
    if var[0] == "t":
        s = kb.steps_up(truth, pred)          # pred is a super-type of truth, s steps up
        if s:
            return 1.0 / (s + 1)              # partial credit 1/(s+1) (Sec. 7.1)
    return 0.0


def pattern_scores(pred, truth, kb):
    p, t = pred.assign(), truth.assign()
    total = sum(_credit(v, val, t[v], kb) for v, val in p.items() if v in t)
    return total / max(len(p), 1), total / max(len(t), 1)


def annotation_scores(table, annotations):
    true_err = {r for (r, _c) in table.errors}
    pred_err = {a.row_id for a in annotations if a.label == "erroneous"}
    tp = len(true_err & pred_err)
    prec = tp / len(pred_err) if pred_err else 0.0
    rec = tp / len(true_err) if true_err else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return prec, rec, f1


def repair_pr(table, annotations, pattern, k):
    """Paper's convention: a tuple with non-empty top-k repairs counts as correct if the
    ground truth is among them. precision = correct / tuples given repairs;
    recall = correct / all errors."""
    cols = pattern.columns
    by_row = {a.row_id: a for a in annotations}
    given = correct = 0
    err_rows = {r for (r, _c) in table.errors}
    for rid, a in by_row.items():
        if a.label != "erroneous" or not a.repairs:
            continue
        given += 1
        truth = tuple(table.clean_rows[rid][c] for c in cols)
        if any(vals == truth for vals, _ in a.repairs[:k]) and rid in err_rows:
            correct += 1
    prec = correct / given if given else 0.0
    rec = correct / len(err_rows) if err_rows else 0.0
    return prec, rec


def f_measure(p, r):
    return 2 * p * r / (p + r) if p + r else 0.0
