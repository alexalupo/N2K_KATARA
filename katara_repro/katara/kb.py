"""Minimal in-memory knowledge base with type and relationship indexes."""
import math
from collections import defaultdict


class KnowledgeBase:
    def __init__(self):
        self._types = defaultdict(set)     # entity -> {types}
        self._members = defaultdict(set)   # type -> {entities}
        self._spo = defaultdict(set)       # (s, rel) -> {o}
        self._pos = defaultdict(set)       # (rel, o) -> {s}
        self._pair = defaultdict(set)      # (s, o) -> {rel}
        self._rel_count = defaultdict(int)
        self.enriched = []                 # facts added from crowd answers (= the job's overlay)
        self.sensitive_enriched = set()    # subset of `enriched` that came from sensitive columns
        self.superclass = {}               # child type -> parent type
        self._cache = {}

    # ---- writes ----
    def add_type(self, entity, type_name):
        if type_name in self._types.get(entity, ()):
            return False
        self._types[entity].add(type_name)
        self._members[type_name].add(entity)
        return True

    def add_fact(self, s, rel, o):
        if o in self._spo.get((s, rel), ()):
            return False
        self._spo[(s, rel)].add(o)
        self._pos[(rel, o)].add(s)
        self._pair[(s, o)].add(rel)
        self._rel_count[rel] += 1
        self._cache.clear()
        return True

    def enrich_fact(self, s, rel, o, sensitive=False):
        if self.add_fact(s, rel, o):
            self.enriched.append((s, rel, o))
            if sensitive:
                self.sensitive_enriched.add((s, rel, o))

    def enrich_type(self, entity, type_name, sensitive=False):
        if self.add_type(entity, type_name):
            self.enriched.append((entity, "type", type_name))
            if sensitive:
                self.sensitive_enriched.add((entity, "type", type_name))

    # ---- reads ----
    def types_of(self, entity):
        return self._types.get(entity, set())

    def has_type(self, entity, type_name):
        return type_name in self._types.get(entity, ())

    def has_fact(self, s, rel, o):
        return o in self._spo.get((s, rel), ())

    def relations_between(self, s, o):
        return self._pair.get((s, o), set())

    def objects(self, s, rel):
        return self._spo.get((s, rel), set())

    def subjects(self, o, rel):
        return self._pos.get((rel, o), set())

    def entities_of_type(self, type_name):
        return sorted(self._members.get(type_name, ()))

    @property
    def n_entities(self):
        return len(self._types)

    @property
    def n_facts(self):
        return sum(self._rel_count.values())

    # ---- statistics used by the paper's scoring model (Sec. 4.1-4.2) ----
    @property
    def n_types(self):
        return len(self._members)

    @property
    def n_relations(self):
        return len(self._rel_count)

    def type_size(self, type_name):
        return len(self._members.get(type_name, ()))

    def rel_size(self, rel):
        return self._rel_count.get(rel, 0)

    def sub_ents(self, rel):
        key = ("sub", rel)
        if key not in self._cache:
            self._cache[key] = {s for (s, r) in self._spo if r == rel and self._spo[(s, r)]}
        return self._cache[key]

    def obj_ents(self, rel):
        key = ("obj", rel)
        if key not in self._cache:
            self._cache[key] = {o for (r, o) in self._pos if r == rel and self._pos[(r, o)]}
        return self._cache[key]

    def coherence(self, type_name, rel, role):
        """subSC / objSC: normalised PMI between a type and a relationship, in [0, 1]."""
        key = ("coh", type_name, rel, role)
        if key in self._cache:
            return self._cache[key]
        ents = self.sub_ents(rel) if role == "sub" else self.obj_ents(rel)
        et = self._members.get(type_name, set())
        n = max(self.n_entities, 1)
        inter = len(et & ents)
        if inter == 0 or not et or not ents:
            val = 0.0
        else:
            p_int, p_t, p_r = inter / n, len(et) / n, len(ents) / n
            pmi = math.log(p_int / (p_r * p_t))
            denom = -math.log(p_int)
            npmi = pmi / denom if denom > 1e-12 else 1.0
            val = (npmi + 1) / 2
        self._cache[key] = val
        return val

    def steps_up(self, sub, sup):
        """Number of subclass steps from `sub` up to `sup` (0 if equal), or None."""
        s, cur = 0, sub
        while cur is not None:
            if cur == sup:
                return s
            cur = self.superclass.get(cur)
            s += 1
        return None

    def copy(self):
        kb = KnowledgeBase()
        kb.superclass = dict(self.superclass)
        for e, ts in self._types.items():
            for t in ts:
                kb.add_type(e, t)
        for (s, rel), objs in self._spo.items():
            for o in objs:
                kb.add_fact(s, rel, o)
        return kb
