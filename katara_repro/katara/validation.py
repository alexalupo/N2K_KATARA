"""Pattern validation with the crowd (KATARA Sec. 5, Algorithm 3), plus disclosure controls.

KATARA: validate the variable with the highest marginal entropy (MUVF), asking q questions
of kt tuples (each to 3 workers); the best-supported option wins; prune; repeat until one
pattern is left.

Disclosure controls added here (defaults off):
  context_mode      what is shown besides the asked column(s): all / mask_sensitive / minimal
  scheduler         "disclosure_aware": priority = entropy / (1 + lambda * disclosure(var)),
                    so low-disclosure variables go first and risky ones may get pruned unasked
  pattern_policy    "skip_sensitive": variables touching a sensitive column are decided from
                    the KB-based ranking and never sent to the crowd
"""
import math
from collections import Counter
from dataclasses import dataclass


@dataclass
class PatternQuestion:
    var: tuple
    options: list
    row_ids: list
    shown_columns: list
    hidden_frac: float = 0.0     # fraction of the context columns that were hidden
    context_mode: str = "all"


class PatternBelief:
    def __init__(self, patterns_with_probs):
        self.patterns = [p for p, _ in patterns_with_probs]
        self.probs = [pr for _, pr in patterns_with_probs]
        self.assigns = [p.assign() for p in self.patterns]
        self.skipped_vars = []

    def variables(self):
        vs = set()
        for a in self.assigns:
            vs.update(a)
        return sorted(vs)

    def marginal(self, var):
        m = {}
        for a, pr in zip(self.assigns, self.probs):
            m[a[var]] = m.get(a[var], 0.0) + pr
        return m

    def entropy(self, var):
        return -sum(p * math.log2(p) for p in self.marginal(var).values() if p > 0)

    def ambiguous_vars(self):
        return [v for v in self.variables() if len(self.marginal(v)) > 1]

    def prune(self, var, answer):
        keep = [k for k, a in enumerate(self.assigns) if a[var] == answer]
        self.patterns = [self.patterns[k] for k in keep]
        self.assigns = [self.assigns[k] for k in keep]
        probs = [self.probs[k] for k in keep]
        total = sum(probs) or 1.0
        self.probs = [p / total for p in probs]

    def top(self):
        i = max(range(len(self.probs)), key=lambda k: self.probs[k])
        return self.patterns[i]


def var_columns(var):
    return [var[1]] if var[0] == "t" else [var[1], var[2]]


def touches_sensitive(var, table):
    return any(c in table.sensitive_cols for c in var_columns(var))


def shown_columns(var, table, mode):
    ncols = len(table.columns)
    cols = var_columns(var)
    if mode == "minimal":
        return list(cols)
    if mode == "mask_sensitive":
        return [c for c in range(ncols) if c in cols or c not in table.sensitive_cols]
    return list(range(ncols))                     # KATARA: all columns as context


def hidden_fraction(var, table, shown):
    context = [c for c in range(len(table.columns)) if c not in var_columns(var)]
    return (len([c for c in context if c not in shown]) / len(context)) if context else 0.0


def var_disclosure(var, table, shown):
    """Sensitivity of asking `var`, in [0, 1]: sensitive cells shown, doubled when the
    identity cell is shown with them (that is what lets an adversary link a person to a value)."""
    sens = table.sensitive_cols
    if not sens:
        return 0.0
    n = sum(1 for c in shown if c in sens)
    return n * (2 if table.identity_col in shown else 1) / (2 * len(sens))


def validate_pattern(table, belief, crowd, cfg, rng):
    """Returns the number of variables validated by the crowd."""
    ncols = len(table.columns)
    if cfg.pattern_policy == "skip_sensitive":
        for v in belief.variables():
            if touches_sensitive(v, table) and len(belief.marginal(v)) > 1:
                marg = belief.marginal(v)
                belief.prune(v, max(marg, key=lambda o: (marg[o], str(o))))
                belief.skipped_vars.append(v)

    def priority(v):
        h = belief.entropy(v)
        if cfg.scheduler == "disclosure_aware":
            h = h / (1 + cfg.disclosure_weight * var_disclosure(v, table, shown_columns(v, table, cfg.context_mode)))
        return (h, belief.entropy(v), v)

    n_validated = 0
    while len(belief.patterns) > 1:
        open_vars = [v for v in belief.variables() if belief.entropy(v) > 1e-12]
        if not open_vars:
            break
        var = max(open_vars, key=priority)
        cols = var_columns(var)
        eligible = [i for i, r in enumerate(table.rows)
                    if all(r[c] not in (None, "") for c in cols)]
        marg = belief.marginal(var)
        options = sorted(marg, key=lambda o: (-marg[o], str(o)))
        shown = shown_columns(var, table, cfg.context_mode)
        hidden = hidden_fraction(var, table, shown)
        votes = Counter()
        for _ in range(cfg.q):
            row_ids = rng.sample(eligible, min(cfg.kt, len(eligible)))
            if cfg.budget_mode == "hard" and not crowd.can_place([(r, c) for r in row_ids for c in shown]):
                break                                  # per-worker budget exhausted: stop asking
            votes[crowd.ask_pattern(PatternQuestion(var, options, row_ids, shown, hidden, cfg.context_mode))] += 1
        if not votes:                                  # could not ask at all: decide from the KB ranking
            belief.prune(var, max(marg, key=lambda o: (marg[o], str(o))))
            belief.skipped_vars.append(var)
            continue
        answer = max(votes, key=lambda o: (votes[o], marg.get(o, 0.0)))
        belief.prune(var, answer)
        n_validated += 1
    return n_validated


def render_question(table, q, anonymous=False):
    """Text a worker would see. anonymous=True replaces column headers by col1, col2, ... so the
    worker must rely on the values and the other columns (used to test how much context matters)."""
    name = (lambda c: f"col{c + 1}") if anonymous else (lambda c: table.columns[c])
    cols = var_columns(q.var)
    names = [name(c) for c in cols]
    if q.var[0] == "t":
        head = f"What is the most accurate type of column '{names[0]}'?"
        opts = [str(o) for o in q.options]
    else:
        head = f"What is the most accurate relationship between '{names[0]}' and '{names[1]}'?"
        opts = [f"{name(i)} --{rel}--> {name(j)}" for i, j, rel in q.options]
    lines = [head] + [f"  ({k + 1}) {o}" for k, o in enumerate(opts)]
    lines.append("Tuples (" + " | ".join(name(c) for c in q.shown_columns) + "):")
    for r in q.row_ids:
        lines.append("  " + " | ".join(str(table.rows[r][c]) for c in q.shown_columns))
    return "\n".join(lines)
