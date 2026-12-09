# KATARA reimplementation + disclosure analysis

A from-scratch, runnable reimplementation of the KATARA pipeline (Chu et al., SIGMOD 2015),
plus a disclosure metric and reconstruction attack for the project. No public KATARA code
was found, so this follows the paper's methodology. Pure Python standard library; tested on 3.12.

    python run_demo.py                     # one run, full report (seed 7)
    python run_demo.py --show-question     # also print what a worker would see
    python compare_to_paper.py             # trend checks vs the paper -> results/paper_comparison.md
    python experiments.py                  # disclosure experiments    -> results/disclosure_experiments.{md,csv}
    python experiments_controls.py         # the three disclosure controls -> results/controls_experiments.{md,csv}
    python tradeoff_study.py               # privacy-utility study, 3 setups x 15 configs x 30 seeds -> results/tradeoff.{md,csv,png}
    python stress_attack.py                # stronger adversaries + collusion, 10 configs x 3 setups x 20 seeds (about 6 min) -> results/stress_attack.{md,csv,png}
    python run_llm_demo.py --dry-run       # LLM-worker pipeline on the real-countries table (mock model; drop --dry-run for a real run)
    python calibrate_llm.py --dry-run      # measure accuracy vs context with an LLM worker (mock model; see the LLM section)
    python demo/server.py --open           # INTERACTIVE DEMO: owner console + worker page in the browser (see below)
    ./reproduce_all.sh                     # regenerate EVERYTHING below from scratch (about 6 minutes), then build report_assets/
    python make_report_assets.py           # figures + key_numbers.md for the report, read from results/*.csv
    python -m unittest discover -s tests   # 53 tests, about 4 seconds

## Layout

| file | role |
|---|---|
| `katara/kb.py` | in-memory KB: types, relationships, type hierarchy, PMI coherence |
| `katara/patterns.py` | table patterns; discovery (tf-idf + coherence scoring); support baseline |
| `katara/validation.py` | entropy-based MUVF scheduler, hard pruning, question rendering |
| `katara/annotate.py` | KB / crowd / erroneous labelling; KB enrichment |
| `katara/repair.py` | instance graphs, inverted lists, top-k repairs |
| `katara/crowd.py` | simulated workers; logs every question's exact cells and worker ids |
| `katara/disclosure.py` | **project**: disclosure metric and linkage attack |
| `katara/attacks.py` | **project**: stronger adversaries (deep linkage, KB-only, inference-aware) and collusion groups |
| `katara/llm_worker.py`, `katara/real_world.py` | **project**: LLM-simulated workers (client, cache, call cap, parsing) and a world of real entities |
| `katara/human_crowd.py`, `katara/demo_backend.py`, `demo/` | **demo**: real people as workers, the owner console, the worker page (see Interactive demo) |
| `katara/overlay.py` | **project**: where crowd-confirmed facts go (shared / local / promote) |
| `katara/synth.py`, `metrics.py`, `pipeline.py`, `config.py` | data, metrics, glue, parameters |

## What follows the paper

- Table pattern = labelled graph (column types, column-pair relationships).
- Candidate scoring: normalised tf-idf per type/relationship (tf = 1/log #entities, idf = log #types / #types of the cell), plus PMI-based subject/object coherence; pattern score = sum; probability = score / sum.
- Validation: validate the highest-entropy variable (Theorem 1), q questions of kt=5 tuples with all columns as context, each asked of 3 workers, most-supported answer wins, prune patterns, repeat until one remains.
- Annotation: fully covered by KB -> kb_validated; for each missing type/relationship ask the crowd yes/no; all yes -> crowd_validated, any no -> erroneous; each yes enriches the KB.
- Repair: instance graphs of the pattern in the KB, inverted lists on (column, value), cost = number of changed cells, k cheapest graphs.
- Metrics: pattern precision/recall with partial credit 1/(s+1) for super-types; repair counted correct if the ground truth is in the top-k.

## Where it differs from the paper (say so in your report)

- Exact string matching (paper: Lucene string similarity, threshold 0.7). Dictionary KB (paper: Jena/SPARQL over Yago and DBpedia). No sub-property reasoning.
- Brute-force enumeration of patterns from the top 4 candidates per variable instead of rank-join (rank-join yields the same top-k; it is only faster).
- The paper says relationship tf-idf is "defined similarly"; this is my interpretation (tf = 1/log #facts of the relationship; idf = log #relationships / #relationships between the two cells).
- The paper's printed NPMI normaliser divides by -Pr(P and T); I used the standard NPMI, which divides by -log Pr. Check this against the PDF.
- The paper does not state k for the top-k patterns; the default here is 20 (see the sensitivity result below).
- No "none of the above" option, no handling of attributes the KB does not cover, all columns shown as context.
- Crowd is simulated (noisy workers, majority of 3). Data is synthetic: two tables of 100 rows, 10% corrupted by swaps or typos, KB with all types but 80% of relationship facts.
- `max_repair_cost` (default off) is NOT in the paper.

## Comparison with the paper (details in `results/paper_comparison.md`)

Absolute numbers are not comparable (synthetic vs real data). Trends checked:

| paper claim | here |
|---|---|
| tf-idf + coherence beats a support baseline (Table 2) | yes: 0.97 vs 0.79 precision (support baseline picks general types) |
| validation P/R high at q=1 and flat after ~3-5 (Fig. 7) | yes: 0.983 at q=1, 1.000 from q=3 |
| MUVF validates 14-24% fewer variables than validating all independently (Table 4) | **depends on k**: 22% at k=5, 37% at k=3, 0% at k>=8. Not a clean replication |
| crowd share grows as KB coverage falls; errors small (Table 5) | yes for relationships (crowd share 0.09 -> 0.35 as coverage 0.9 -> 0.6) |
| repair recall driven by KB coverage; F saturates at small k (Fig. 8, Tables 6-7) | yes: recall 0.50 / 0.73 / 0.85 at coverage 0.6 / 0.8 / 0.9; F flat after k=3 |
| repair precision about 1.0 (Tables 6-7) | **not reproduced** with the paper's ranking: 0.55-0.87 with perfect workers, because the true instance graph is often missing from the incomplete KB and only distant graphs remain. A cap of 1 changed cell gives 0.91-0.97, but that is tuned to our single-cell errors |

## Disclosure metric and attack (project contribution; not in the paper)

Threat model: an honest-but-curious party sees the exact cells of every question routed to it.
Views: one worker (mean / worst of a pool of 20) and the platform (all questions pooled, equivalent to full collusion).

- `cells_frac`, `sens_frac`: share of all cells / sensitive cells seen.
- Linkage attack: cells shown together are linked; from each row's identity value the adversary walks the link graph (depth <= 3) and guesses the sensitive value if exactly one is nearest. This is a simple adversary, so it gives a lower bound on leakage.
- `adversary accuracy` = inferred value where available, else guess the most common value. `blind` = always guess the most common value. Leakage = adversary accuracy - blind.

Findings (`results/disclosure_experiments.md`, 10 seeds x 2 tables):
- Showing only the asked columns instead of all columns lowers platform-level adversary accuracy from 0.64 to 0.27 at kt=5, q=5, and removes the dependence on kt and q.
- With all columns shown, disclosure rises steadily with kt and q (platform 0.29 -> 0.64).
- A floor remains (platform 0.27 vs blind 0.08): annotation questions reveal identity/sensitive cell pairs directly (the sensitive column is linked to the identity column by an edge). Context controls do not touch this; per-worker caps or masking in annotation questions are needed.
- Spreading questions over more workers cuts the mean worker's accuracy (0.48 -> 0.11 for pool 5 -> 80) but not the platform's, which is why collusion/platform views matter.
- The accuracy cost of removing context is NOT measured. Section B of the experiments shows illustrative penalties only; measuring it needs real or LLM-simulated workers.

## Disclosure controls (project work; all off by default, so plain KATARA is unchanged)

Defaults reproduce the plain-KATARA run exactly (same questions, same numbers); every control is opt-in via `Config`
or a `run_demo.py` flag. Full tables: `results/controls_experiments.md`. Adversary accuracy below is the linkage
adversary's accuracy on the sensitive column; blind guessing scores 0.079.

| control | what it does | config |
|---|---|---|
| Context masking | pattern questions show all columns (KATARA), all but sensitive ones, or only the asked columns | `context_mode` |
| Owner policies | variables / pieces touching a sensitive column are never sent to the crowd; decided from the KB ranking or left unverified | `pattern_policy`, `annotation_policy` |
| Assignment + budget | give each question to the least-exposed workers; optional per-worker cap on sensitive cells, soft (count violations) or hard (never exceed) | `assignment`, `worker_budget`, `budget_mode` |
| Disclosure-aware scheduler | priority = entropy / (1 + lambda x disclosure), so low-disclosure variables are asked first | `scheduler`, `disclosure_weight` |
| KB overlay | each job learns into its own copy; the owner decides what is promoted to the shared KB | `overlay.KBSession`, `run_batches` |

**What the experiments show (both tables, 10 seeds):**

- **Context + policies (E).** Plain KATARA: platform adversary 0.641, worst worker 0.307, detection recall 0.990, 100 questions.
  Masking sensitive context alone: platform 0.390 at no cost in recall. Masking context and skipping sensitive variables *and*
  sensitive annotation pieces: the weak linkage adversary falls to blind (0.079 for every view) and 0.00 sensitive cells are seen (**but see the stress test: an inference-aware adversary still gains 0.13-0.22**), at the price of
  detection recall 0.725 (F1 0.789 vs 0.915) and 62 instead of 100 questions. The recall loss comes entirely from skipping
  annotation: errors in sensitive columns can no longer be verified. Pattern precision stays 1.000 in every row, but that is
  because discovery already ranks the right pattern first on these tables; it would not hold on harder data.
- **Assignment and budget (D).** Balancing halves the most any worker sees (27.4 -> 13.8 sensitive cells) and lowers the worst
  worker (0.307 -> 0.206) but not the platform (0.641 -> 0.650). A soft budget below what the pool can carry (about 14 here)
  changes nothing; it only counts violations. A hard budget enforces the cap (10 -> exactly 10, 5 -> exactly 5) and lowers the
  platform too (0.549 and 0.323), paid for in detection recall (0.900 and 0.780).
- **KB overlay (G, four successive batches of one source).** Shared KB (paper): 270.8 annotation questions in total, but 84.1
  sensitive facts end up in the shared KB. Promote non-sensitive only: 326.5 questions, 0 sensitive facts shared. Local only:
  377.0 questions, nothing shared. So keeping sensitive facts out costs roughly 56 extra questions per four batches, and
  discarding everything costs about 106.
- **Disclosure-aware scheduler (F): no measurable effect.** The two schedulers never choose a different first variable on these
  tables. At top-k=5 the sensitive variable is pruned by coupling under either ordering; at top-k=20 it is asked under either
  ordering, even with lambda = 1000. The mechanism works on a constructed case (see `tests/test_controls.py`) but is unproven on
  this data. Do not claim a benefit from it without a table where a sensitive variable is coupled to a low-disclosure one.

**Caveats that apply to all of the above**

- Sensitive columns are designated by hand. Three designations are tested (see the tradeoff study); the qualitative conclusions hold in all three, but the size of the recall cost depends on how many columns are sensitive.
- Workers are simulated. `context_penalty` is an assumed accuracy drop, not a measurement; with q=5 and majority voting even a
  0.15 penalty barely moves pattern precision, so the accuracy cost of hiding context is still unmeasured.
- Unless stated otherwise the adversary is the simple linkage heuristic, so those figures are lower bounds; the stress test shows by how much they can understate.
- Skipping sensitive pieces trades recall for privacy; whether that is acceptable depends on the application.

## Privacy-utility tradeoff study (`python tradeoff_study.py`)

> **Correction (see the stress test below).** Every leakage figure in this section is for the weak linkage adversary. The 0.000 leakage for "mask + skip both" means that adversary learns nothing; an inference-aware adversary still gains 0.13-0.22 from the same questions. Read this section as the weak-adversary view only.

Fifteen configurations of the controls x three sensitive-column setups (A: last column; B: column 1; C: last two
columns) x 30 seeds x both tables. Leakage = adversary accuracy minus blind-guess accuracy (0 = the questions teach the
adversary nothing). Intervals are 95% CIs over seeds, so they capture sampling variability of the synthetic data only,
not uncertainty about the model's assumptions. Full tables: `results/tradeoff.md`; figures: `results/tradeoff_platform.png`
(all questions pooled) and `results/tradeoff_worker.png` (worst single worker).

| | setup A | setup B | setup C |
|---|---|---|---|
| plain KATARA: platform leakage / detection recall | 0.574 / 0.997 | 0.621 / 0.997 | 0.557 / 0.997 |
| mask sensitive context | 0.333 / 0.997 | 0.412 / 0.997 | 0.307 / 0.997 |
| mask + skip sensitive pattern variables | 0.241 / 0.997 | 0.260 / 0.993 | 0.184 / 0.997 |
| mask + skip both policies | 0.000 / 0.698 | 0.000 / 0.790 | 0.000 / 0.460 |
| mask + skip pattern + hard budget 10 | 0.240 / 0.997 | 0.264 / 0.998 | 0.164 / 0.950 |

What holds in all three setups:

- Hiding sensitive context removes 34-45% of platform leakage at no recall cost; additionally deciding sensitive pattern
  variables from the KB removes 58-67% in total, still at no recall cost.
- Driving leakage to zero requires skipping sensitive annotation, and the recall price depends on the setup:
  0.698 / 0.790 / 0.460. With two sensitive columns almost half the checkable pieces are off limits.
- Balanced assignment roughly halves the worst single worker (0.236 / 0.252 / 0.225 -> 0.129 / 0.135 / 0.121) but leaves the
  platform unchanged.
- A hard per-worker budget has to be sized to the data: 20 does nothing in A and B but costs recall in C (0.812), because
  two sensitive columns mean about twice the cells to place. A sensible budget is around (sensitive cells x workers per
  question / pool size), and anything below that is paid for in verification.
- The configurations marked Pareto in `results/tradeoff.md` differ by setup and some differences are inside the CI, so read
  the frontier as indicative, not as a ranking.

What this study cannot tell you:

- **Accuracy cost of hiding context.** Workers are simulated with accuracy independent of context. With a zero penalty,
  "minimal context" looks free; that is an artefact of the simulation, not a finding.
- **Cost of skipping pattern variables.** Pattern precision is 1.000 in nearly every cell because discovery already ranks the
  right pattern first on these tables. On harder data, deciding sensitive variables from the KB alone would cost accuracy.
- **A stronger adversary.** Leakage figures are for the simple linkage heuristic and are lower bounds.

## Stress test against stronger adversaries (`python stress_attack.py`)

The weak linkage attack used so far only reads cells that were shown. `katara/attacks.py` adds adversaries that also *infer*:
**L1** deep linkage (depth 6, votes among equally near candidates); **K0** knows every identity and the public KB but ignores the
questions; **K1** inference-aware: the questions plus the KB, pushing any non-sensitive cell shown with the identity through
the KB along the table's schema toward the sensitive column. Two models of the public KB: **full** (it holds 80% of all facts,
sensitive ones included, as our synthetic KB does) and **private** (facts about the table's individuals removed, general
world knowledge such as city-to-country kept). Collusion: k workers pool their questions (k=20 is the whole platform).
20 seeds, 3 setups; tables and figure in `results/stress_attack.{md,png}`.

Platform leakage over blind guessing, inference-aware adversary, private-KB model (the weak adversary's figure in brackets):

| configuration | setup A | setup B | setup C | detection recall (A / B / C) |
|---|---|---|---|---|
| plain KATARA | 0.588 [0.570] | 0.631 [0.616] | 0.580 [0.555] | 0.995 |
| mask + skip pattern | 0.353 [0.237] | 0.400 [0.264] | 0.288 [0.185] | 0.995 |
| mask + skip both | **0.191 [0.000]** | **0.223 [0.000]** | **0.127 [0.000]** | 0.723 / 0.780 / 0.468 |
| minimal + skip both | 0.053 [0.000] | 0.037 [0.000] | 0.070 [0.000] | 0.723 / 0.780 / 0.468 |

Findings:

1. **"Zero leakage" does not survive an inference-aware adversary.** Hiding and skipping the sensitive column removes what the
   weak attack can read, but the adversary still infers the value from visible correlated columns (in `players`, the club city
   plus the public city-to-country fact reveals nationality). The residual is concentrated in `players` (0.25-0.43 per table
   under "mask + skip both" in a 10-seed check) and is about zero for `countries`.
2. **Masking only the sensitive column is weaker than showing only the asked columns.** Masking leaves the other columns beside
   the identity, which is what the inference uses. "Minimal + skip both" is the strongest configuration in every setup, with
   the same recall cost as "mask + skip both". Skipping the sensitive *pattern* variables matters in addition: without it,
   setup B leaks 0.147 instead of 0.037, because the asked variable itself shows identity and sensitive value together.
3. **Collusion is the dominant factor, and per-worker caps do not touch it.** In setup A plain KATARA's leakage is 0.137 for one
   worker, 0.421 for five colluding, 0.588 for the platform; a hard budget of 10 gives 0.090 / 0.322 / 0.491. Only removing the
   information at the source flattens the curve ("minimal + skip both": 0.007 / 0.034 / 0.053).
4. **The threat-model assumption matters more than any control.** If the sensitive facts are already in the public KB, as our
   synthetic KB has them, an adversary who knows the identities gets 0.76-0.80 accuracy without seeing a single question
   (K0, full KB). Against that baseline the questions add 0.16-0.19 for plain KATARA and 0.00-0.05 for the strongest
   configurations. The "over blind" figures above assume the individuals' facts are not public.

Caveats specific to this study:

- In `players`, nationality equals the country of the club's city *by construction*, so the inference is unusually strong. Real
  correlations are weaker; the lesson (hiding one column does not hide what the others imply) transfers, the size does not.
- The K-adversaries know the table's schema and every identity; that is generous to the attacker but plausible for a platform.
- The private-KB model removes facts about identity entities. That is a modelling choice, and it sits uneasily with KATARA,
  which validates tuples against a KB that is supposed to know the entities. For truly private individuals most pieces would go
  to the crowd, which our workloads do not reflect.
- The accuracy cost of "minimal" context is still unmeasured (simulated workers), so its advantage here is an upper bound; the LLM-worker section describes how to measure it.

## Interactive demo (for a demo paper)

A browser app, standard library only (no installs). One person plays the data owner, another (or the same person in a second tab) plays a crowd worker.

    python demo/server.py --open          # owner console opens; the worker page is http://127.0.0.1:8000/worker

**Owner console** (`/owner`)
1. Pick a table and tick which columns are sensitive.
2. Choose how much workers see: everything / everything except the sensitive columns / only the columns each question asks about. Optionally never ask about sensitive columns, and cap how many sensitive cells one worker may see.
3. The page shows, live, **what a worker would see** (hidden columns appear as black redaction bars) and **the tradeoff**: a chart of what workers learn about sensitive values against how many real errors are still caught, for four preset ways of running the job and for your settings, plus a metrics table against plain KATARA. These are estimates from 6 simulated runs on that table.
4. **Start cleaning job** runs the real pipeline. Watch the questions, how many sensitive cells each worker has seen, and the final result: which rows were flagged, which were real injected errors, suggested fixes, and how much leaked.

**Worker page** (`/worker`): pick a worker number, then answer what appears. Pattern questions show a few rows (only the columns the owner allows) with options to choose from; yes/no questions show one statement. A dark bar says that part of the record is withheld on purpose. If the owner set a limit, the page shows how much of it you have used, and stops sending tasks once it is reached.

How the pieces fit: the pipeline asks each question to `workers` voters. `HumanCrowd` first offers it to the people on the worker page; the owner chooses how many people answer each question (1 to 3) and the remaining votes are simulated, so one person can finish a whole job. "Fast-forward" lets simulated workers answer the rest. Exposure is counted when a task is **shown** to a worker, not when they answer, because seeing is what leaks. Every shown cell goes into the same log the experiments use, so the owner's numbers are measured the same way.

Tables (`katara/synth.py`, `katara/real_world.py`):
- **Patient records (fake)**: generated patients with real cities and countries; diagnosis is sensitive and is *not needed* to check city and country. Hiding it costs nothing, which is the realistic case for the demo.
- **Football players (synthetic)**: nationality is sensitive and also takes part in the cleaning, so there is a real tradeoff.
- **Countries (real)**.

To make figures for the paper: `pip install playwright && playwright install chromium`, then `python demo/make_screenshots.py patients` (or `players`). Screenshots land in `demo/shots/`; a set is included. The answers in that script are scripted, so use it for figures, not data.

Limits, to state in the paper:
- Workers other than the people you recruit are simulated, and the tradeoff chart is an estimate from simulation, not a measurement on people.
- One job at a time, no login, nothing saved between runs. Do not use it on real sensitive data. `--host 0.0.0.0` lets other computers join as workers but exposes the app to your network.
- The "typical question" preview shows one example question; a real job asks many, and the chart accounts for all of them.
- The pipeline asks questions one at a time, so with several people answering, they wait on each other.
- A small table (30 rows) keeps a live job to about 25 questions; larger tables ask more.

## Reproducing everything, and the report assets

`./reproduce_all.sh` runs the tests and every experiment and rebuilds `report_assets/`. It takes about 6 minutes on a laptop-class
machine (measured: reimplementation comparison 83 s, first disclosure experiments 22 s, controls 49 s, tradeoff study 82 s, stress
test 72 s). It does not run the real-LLM scripts, which need an API key and cost money.

Checked: the project was copied into an empty directory with no results, everything was regenerated, and all nine result files
(`tradeoff`, `stress_attack`, `controls_experiments`, `disclosure_experiments` as csv and md, and `paper_comparison.md`) plus
`report_assets/key_numbers.md` came out byte-for-byte identical to the originals, across separate processes.

`report_assets/` holds what the report needs:

| file | use |
|---|---|
| `fig1_pipeline.png` | the updated KATARA pipeline (what is original, what was added, where the untrusted zone is) |
| `fig2_tradeoff_platform.png`, `fig3_tradeoff_worker.png` | privacy-utility tradeoff against the weak adversary (platform / worst worker) |
| `fig4_stress_test.png` | weak vs inference-aware adversary, and the effect of collusion |
| `fig5_overlay.png` | the KB-overlay tradeoff: questions saved vs sensitive facts written to the shared KB |
| `key_numbers.md` | every number worth quoting, read from the CSVs, each table naming its source and seed count |
| `table_paper_comparison.md` | the reimplementation-versus-paper trend checks |

The tradeoff study (30 seeds) and the stress test (20 seeds) use different numbers of seeds, so the same configuration can show a
slightly different recall in each (for example 0.698 vs 0.723 for "mask + skip both" in setup A). Quote each table from one source.

## LLM-simulated workers (built and tested offline; **not yet run against a live model**)

The simulated crowd assumes independent workers with a fixed accuracy, and the effect of hiding context was only an assumed
penalty. This replaces those assumptions with an LLM that answers the same questions. It was written in a sandbox with no
internet access, so everything is tested against a mock model; the real-API client (`AnthropicClient`) has not been exercised
live. **No number in this README comes from an LLM.** Run the small smoke test first.

What exists:

- `katara/llm_worker.py`: `AnthropicClient`, `CachedClient` (on-disk cache so reruns are free and reproducible, plus a hard cap
  on uncached calls, `BudgetExceeded`), prompts, strict parsing (unparseable replies are replaced by a random choice and
  counted), and `LLMCrowd`, a drop-in for `SimulatedCrowd` that keeps the logging and worker assignment.
- `katara/real_world.py`: 34 real countries with capitals, continents and languages, plus 14 other cities. The synthetic names
  ("Valdoria") cannot be grounded by any model, so measuring on them would only test the column headers.
- `calibrate_llm.py`: asks the LLM the same pattern-validation questions under every combination of context mode (all /
  mask_sensitive / minimal) x headers (named / anonymous) x tuples shown (1 / 5) and reports per-call and majority accuracy with
  Wilson 95% intervals. The anonymous-header condition is the one where context should matter, because with named headers the
  answer can often be read off the column names.
- `rerun_with_calibration.py`: feeds the measured accuracy per context mode back in as `Config.context_accuracy`, replacing
  `context_penalty`, and compares pattern precision with and without it.
- `run_llm_demo.py`: the whole pipeline with LLM workers next to the simulated crowd, so you can see whether "0.9 accurate,
  independent errors" resembles a real model (false error flags, invalid replies).

How to run it (in this order):

1. `pip install anthropic`, then set `ANTHROPIC_API_KEY`. The default model is `claude-haiku-5-5`; set `KATARA_LLM_MODEL` to
   change it, and check the name and pricing on your account. If a model rejects the temperature parameter, pass `--temperature none`.
2. Smoke test, about 100 calls: `python run_llm_demo.py --max-calls 150`.
3. Small calibration, 324 calls: `python calibrate_llm.py --n 3 --max-calls 400`. Read the output before spending more.
4. Fuller calibration: `--n 10` is 1,080 calls and `--n 20` is 2,160 (cached answers are reused, so raise `--max-calls` and rerun).
5. `python rerun_with_calibration.py --headers named`, then `--headers anonymous`, with `--q 1` and `--q 5`.

Cost control: every call goes through the cache and the `--max-calls` cap, which counts uncached calls only. The scripts print
the exact number of calls before they start.

What to expect, and how to read it (I do not know the results):

- With real entities and informative headers, an LLM may answer almost every question correctly whatever the context, which
  would mean hiding context costs nothing for this kind of data. That is a finding, but a conditional one.
- With anonymous headers, accuracy should fall as context is removed, which gives you a measured accuracy-versus-context curve.
- Either way, report the intervals: with n=10 per variable per condition they are wide.

Caveats to state in the report:

- An LLM is a proxy for crowd workers, not a measurement of them. Its errors are correlated across "workers" (same model; only
  sampling temperature separates them), so a majority of three helps less than it would with independent humans.
- The calibration is on public, well-known entities, and is transferred to the synthetic tables by assumption.
- Relationship labels such as `hasCapital` carry meaning even when headers are anonymized.
- Sending table rows to a hosted model is itself a disclosure to a third party, which is the problem this project studies. Use it
  only on public data, never on a genuinely sensitive table.
- Using an LLM as part of the experiment is a use of AI separate from AI-assisted coding; acknowledge both.

## Output of `python run_demo.py --show-question` (seed 7)

```
Example first pattern-validation question (what a worker would see):

What is the most accurate type of column 'capital'?
  (1) Capital
  (2) City
  (3) Place
Tuples (country | capital | continent | language):
  Quarolen | Zetu | North America | Qalenmiish
  Patuqua | Bami | Asia | Fenkoroish
  Lulumar | Nebagor | Asia | Thiquaish
  Miko | Nethi | Africa | Gorzefenish
  Mituro | Quathi | Africa | Qualenmiish

=== table: countries (injected errors: 10) ===
final pattern          : col0:Country, col1:Capital, col2:Continent, col3:Language, col0-hasCapital->col1, col0-locatedIn->col2, col0-officialLanguage->col3
pattern P/R  support baseline: 0.83 / 0.83
pattern P/R  ours, before crowd: 1.00 / 1.00
pattern P/R  ours, after crowd : 1.00 / 1.00
variables validated    : MUVF 3 vs all-independent 3
questions              : 15 pattern, 75 annotation
row labels             : {'erroneous': 11, 'kb_validated': 46, 'crowd_validated': 43}
pieces (kb/crowd/error): types {'kb': 396, 'error': 4} | rels {'kb': 229, 'error': 12, 'crowd': 59}
KB facts added         : 59
error detection P/R/F1 : 0.82 / 0.90 / 0.86
repair P/R at k=3      : 0.64 / 0.70
-- disclosure (not in the paper) --
worker_mean   cells seen 0.15 | sensitive seen 0.14 | inferred 0.13 (precision 0.85) | adversary accuracy 0.24
worker_worst  cells seen 0.28 | sensitive seen 0.28 | inferred 0.27 (precision 0.87) | adversary accuracy 0.33
platform      cells seen 0.69 | sensitive seen 0.64 | inferred 0.62 (precision 0.93) | adversary accuracy 0.66
blind-guess baseline   : 0.12   (leakage = adversary accuracy - blind)

=== table: players (injected errors: 10) ===
final pattern          : col0:Player, col1:Club, col2:City, col3:Country, col0-playsFor->col1, col0-nationality->col3, col1-basedIn->col2, col2-locatedIn->col3
pattern P/R  support baseline: 0.81 / 0.81
pattern P/R  ours, before crowd: 0.94 / 0.94
pattern P/R  ours, after crowd : 1.00 / 1.00
variables validated    : MUVF 3 vs all-independent 3
questions              : 15 pattern, 94 annotation
row labels             : {'crowd_validated': 44, 'kb_validated': 43, 'erroneous': 13}
pieces (kb/crowd/error): types {'kb': 396, 'error': 4} | rels {'kb': 310, 'crowd': 66, 'error': 24}
KB facts added         : 66
error detection P/R/F1 : 0.77 / 1.00 / 0.87
repair P/R at k=3      : 0.58 / 0.70
-- disclosure (not in the paper) --
worker_mean   cells seen 0.17 | sensitive seen 0.17 | inferred 0.13 (precision 0.95) | adversary accuracy 0.16
worker_worst  cells seen 0.26 | sensitive seen 0.25 | inferred 0.25 (precision 1.00) | adversary accuracy 0.28
platform      cells seen 0.74 | sensitive seen 0.77 | inferred 0.67 (precision 0.97) | adversary accuracy 0.68
blind-guess baseline   : 0.03   (leakage = adversary accuracy - blind)

```

## Known limitations

- Synthetic, easy tables: pattern discovery is almost always right before the crowd, so validation has little to fix, and the scheduler has nothing to improve.
- Workers are simulated, with accuracy independent of context unless `context_penalty` is set.
- Sensitive columns are designated by hand; the benchmark has no real sensitive data.
- Single curious worker / platform only; no colluding subsets and no adversary with auxiliary knowledge.
