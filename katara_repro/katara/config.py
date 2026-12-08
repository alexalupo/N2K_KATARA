from dataclasses import dataclass


@dataclass
class Config:
    seed: int = 7
    # world / KB
    world: str = "synthetic"       # "synthetic" (unknowable names) | "real" (real countries; countries table only)
    n_countries: int = 120
    cities_per_country: int = 3
    n_players: int = 400
    kb_coverage: float = 0.8       # fraction of true relationship facts present in the KB
    # tables
    sensitive_cols: tuple = None   # owner-chosen sensitive columns (overrides sensitive_setup), e.g. (3,)
    sensitive_setup: str = "A"     # which columns are sensitive: A = last column, B = column 1, C = last two columns
    n_rows: int = 100
    error_rate: float = 0.10
    # pattern discovery
    min_support: float = 0.3
    top_m: int = 4                 # candidates kept per variable
    max_patterns: int = 20
    # crowd + pattern validation (paper: kt=5, q=5 on Yago / q=3 on DBpedia, 3 workers/question)
    accuracy: float = 0.90         # per-worker accuracy of the simulated crowd
    workers: int = 3
    kt: int = 5
    q: int = 5
    # annotation / repair
    ask_when_no_match: bool = True
    repair_k: int = 3
    repair_k_max: int = 9
    max_repair_cost: int = None    # NOT in the paper: drop repairs that change more than this many cells
    # ---- disclosure controls (NOT in the paper); defaults reproduce plain KATARA ----
    pool_size: int = 20            # distinct workers; each question goes to `workers` of them
    # what a pattern-validation question shows besides the asked column(s)
    context_mode: str = "all"      # "all" (KATARA) | "mask_sensitive" | "minimal"
    context_penalty: float = 0.0   # ASSUMED accuracy drop if ALL context were hidden; scaled by fraction hidden
    context_accuracy: dict = None  # MEASURED per-worker accuracy by context mode, e.g. {"all": .97, "minimal": .91};
                                   # overrides accuracy / context_penalty for pattern questions (see calibrate_llm.py)
    # scheduling
    scheduler: str = "muvf"        # "muvf" (KATARA) | "disclosure_aware"
    disclosure_weight: float = 3.0 # lambda in priority = entropy / (1 + lambda * disclosure)
    # owner policies for variables / pieces that touch a sensitive column
    pattern_policy: str = "validate_all"     # "validate_all" | "skip_sensitive" (decide from the KB, never ask the crowd)
    annotation_policy: str = "all"           # "all" | "skip_sensitive" (do not send these pieces to the crowd)
    # who sees what
    assignment: str = "random"     # "random" | "balanced" (give each question to the least-exposed workers)
    worker_budget: int = None      # max distinct sensitive cells one worker may see
    budget_mode: str = "soft"      # "soft": exceed it if needed and count violations | "hard": never exceed it;
                                   # questions that cannot be placed are not asked (decided from the KB instead)
