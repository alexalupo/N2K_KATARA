"""LLM-simulated crowd workers (project work; not in the KATARA paper).

Replaces the noisy-oracle workers with an LLM that answers the same questions a human would see.
Two uses:
  * calibrate_llm.py   measure the LLM's accuracy per context mode, then feed it back as Config.context_accuracy
  * run_llm_demo.py    run the whole pipeline with LLM workers

Safety and cost controls: every call goes through CachedClient (on-disk cache, so reruns are free and
reproducible) which counts uncached calls and raises BudgetExceeded at `max_calls`.

IMPORTANT: sending table rows to a hosted LLM is exactly the kind of disclosure this project studies.
Only use it on public data such as the real-countries world; never on genuinely sensitive tables.
"""
import hashlib
import json
import os
import re
import time

from .crowd import SimulatedCrowd
from .validation import render_question

DEFAULT_MODEL = os.environ.get("KATARA_LLM_MODEL", "claude-haiku-5-5")   # check the name on your account


class BudgetExceeded(RuntimeError):
    pass


class LLMClient:
    def complete(self, prompt, worker=0, temperature=0.7, meta=None):
        raise NotImplementedError


class AnthropicClient(LLMClient):
    """Thin wrapper over the Anthropic SDK (pip install anthropic; set ANTHROPIC_API_KEY).
    Not exercised in the offline sandbox this was written in: run a handful of calls first."""

    def __init__(self, model=DEFAULT_MODEL, max_tokens=16, retries=4):
        try:
            import anthropic
        except ImportError as e:
            raise RuntimeError("pip install anthropic, and set ANTHROPIC_API_KEY") from e
        self._api = anthropic.Anthropic()
        self.model, self.max_tokens, self.retries = model, max_tokens, retries

    def complete(self, prompt, worker=0, temperature=0.7, meta=None):
        kwargs = dict(model=self.model, max_tokens=self.max_tokens,
                      messages=[{"role": "user", "content": prompt}])
        if temperature is not None:
            kwargs["temperature"] = temperature
        for attempt in range(self.retries):
            try:
                msg = self._api.messages.create(**kwargs)
                return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            except Exception:
                if attempt == self.retries - 1:
                    raise
                time.sleep(2 ** attempt)


class MockLLM(LLMClient):
    """Offline stand-in for tests and dry runs. `fn(prompt, worker, temperature, meta) -> str`."""

    def __init__(self, fn):
        self.fn = fn

    def complete(self, prompt, worker=0, temperature=0.7, meta=None):
        return self.fn(prompt, worker, temperature, meta or {})


class CachedClient(LLMClient):
    """On-disk JSONL cache keyed by (model, worker, temperature, prompt) + a hard cap on uncached calls."""

    def __init__(self, inner, path=None, max_calls=None, model="mock"):
        self.inner, self.path, self.max_calls, self.model = inner, path, max_calls, model
        self.calls = self.hits = 0
        self._cache = {}
        if path and os.path.exists(path):
            for line in open(path):
                rec = json.loads(line)
                self._cache[rec["k"]] = rec["v"]

    def _key(self, prompt, worker, temperature):
        return hashlib.sha256(json.dumps([self.model, worker, temperature, prompt]).encode()).hexdigest()

    def complete(self, prompt, worker=0, temperature=0.7, meta=None):
        k = self._key(prompt, worker, temperature)
        if k in self._cache:
            self.hits += 1
            return self._cache[k]
        if self.max_calls is not None and self.calls >= self.max_calls:
            raise BudgetExceeded(f"reached the cap of {self.max_calls} uncached LLM calls")
        v = self.inner.complete(prompt, worker, temperature, meta)
        self.calls += 1
        self._cache[k] = v
        if self.path:
            with open(self.path, "a") as f:
                f.write(json.dumps({"k": k, "v": v}) + "\n")
        return v


# ---------------- prompts and parsing ----------------
PATTERN_INSTRUCTIONS = ("You are a crowd worker helping to clean a data table using a knowledge base. "
                        "Look at the sample rows and answer the question. "
                        "Reply with ONLY the number of the best option.\n\n")
FACT_INSTRUCTIONS = ("You are a crowd worker checking facts in a data table. "
                     "Reply with ONLY the word YES or NO.\n\n")


def pattern_prompt(table, q, anonymous=False):
    return PATTERN_INSTRUCTIONS + render_question(table, q, anonymous)


def fact_prompt(piece, values):
    if piece[0] == "t":
        return FACT_INSTRUCTIONS + f"Is it true that '{values[0]}' is of the type '{piece[2]}'?"
    return FACT_INSTRUCTIONS + (f"Is it true that '{values[0]}' has the relationship '{piece[3]}' "
                                f"to '{values[1]}' (that is: {values[0]} --{piece[3]}--> {values[1]})?")


def parse_choice(text, n_options):
    """First integer in the reply if it names a valid option, else None."""
    m = re.search(r"\d+", text or "")
    if m and 1 <= int(m.group()) <= n_options:
        return int(m.group()) - 1
    return None


def parse_yes_no(text):
    t = (text or "").strip().upper()
    if t.startswith("YES"):
        return True
    if t.startswith("NO"):
        return False
    return None


class LLMCrowd(SimulatedCrowd):
    """Same interface, logging and assignment as SimulatedCrowd, but the votes come from an LLM.
    Unparseable replies are replaced by a random choice and counted in `invalid`."""

    def __init__(self, world, truth_pattern, workers, rng, table, client, temperature=0.7,
                 anonymous=False, **kw):
        super().__init__(world, truth_pattern, accuracy=1.0, workers=workers, rng=rng, **kw)
        self.table, self.client = table, client
        self.temperature, self.anonymous = temperature, anonymous
        self.invalid = 0
        self.calls = 0

    def _pattern_votes(self, q):
        prompt = pattern_prompt(self.table, q, self.anonymous)
        truth = self.truth.get(q.var)
        meta = {"kind": "pattern", "truth_index": q.options.index(truth) if truth in q.options else None,
                "context_mode": q.context_mode, "anonymous": self.anonymous}
        votes = []
        for w in range(self.workers):
            self.calls += 1
            idx = parse_choice(self.client.complete(prompt, w, self.temperature, meta), len(q.options))
            if idx is None:
                self.invalid += 1
                idx = self.rng.randrange(len(q.options))
            votes.append(q.options[idx])
        return votes

    def _fact_votes(self, piece, values):
        if piece[0] == "t":
            truth = self.world.kb.has_type(values[0], piece[2])
        else:
            truth = self.world.kb.has_fact(values[0], piece[3], values[1])
        prompt = fact_prompt(piece, values)
        meta = {"kind": "fact", "truth": truth}
        votes = []
        for w in range(self.workers):
            self.calls += 1
            v = parse_yes_no(self.client.complete(prompt, w, self.temperature, meta))
            if v is None:
                self.invalid += 1
                v = self.rng.random() < 0.5
            votes.append(v)
        return votes
