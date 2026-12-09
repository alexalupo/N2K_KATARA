# KATARA reimplementation vs. the paper

60 table runs (30 seeds x 2 synthetic tables). Paper numbers are from Chu et al., SIGMOD 2015.

## 1. Pattern discovery (paper Table 2): is the tf-idf + coherence ranking better than a support baseline?
| method | precision | recall | paper reports |
|---|---|---|---|
| Support baseline | 0.79 | 0.79 | P .51-.65, R .51-.70 |
| Ours (tf-idf + coherence), before crowd | 0.97 | 0.97 | RankJoin: P .71-.86, R .77-.89 |

Trend check: ranking by tf-idf + coherence beats the support baseline.

## 2. Pattern validation vs questions per variable q (paper Fig. 7 / App. C)
Paper: P/R already high at q=1, converging by q=5 (Yago) or q=3 (DBpedia).
| q | pattern precision after crowd | recall | pattern questions / table |
|---|---|---|---|
| 1 | 0.983 | 0.983 | 3.1 |
| 2 | 0.999 | 0.999 | 6.2 |
| 3 | 1.000 | 1.000 | 9.3 |
| 5 | 1.000 | 1.000 | 15.6 |
| 7 | 1.000 | 1.000 | 21.8 |
| 9 | 1.000 | 1.000 | 28.1 |

Trend check: high from q=1 and flat afterwards. Our crowd is a simulated noisy oracle, so this checks the mechanism, not real worker behaviour.

## 3. Scheduling: MUVF vs validating all variables independently (paper Table 4)
Paper: MUVF validates 14-24% fewer variables (e.g. 64 vs 79, 81 vs 105, 24 vs 28 on Yago).
| top-k patterns kept | MUVF variables | all-independent variables | saved |
|---|---|---|---|
| 3 | 66 | 105 | 37% |
| 5 | 120 | 153 | 22% |
| 8 | 180 | 180 | 0% |
| 20 | 187 | 187 | 0% |
| 500 | 187 | 187 | 0% |

Caveat: the paper does not state k. Savings appear only when the candidate set is small enough to couple the variables (k<=5 here) and vanish when we enumerate the full product. Report this as a sensitivity result, not a replication.

## 4. Annotation breakdown (paper Table 5)
Paper: types kb .60-.90 / crowd .10-.39 / error <=.05; relationships kb .56-.91 / crowd .09-.42 / error <=.05.
| KB coverage of facts | types kb/crowd/error | relationships kb/crowd/error |
|---|---|---|
| 0.6 | 0.99 / 0.00 / 0.01 | 0.59 / 0.35 / 0.06 |
| 0.8 | 0.99 / 0.00 / 0.01 | 0.77 / 0.18 / 0.05 |
| 0.9 | 0.99 / 0.00 / 0.01 | 0.86 / 0.09 / 0.05 |

Trend check: the crowd share grows as KB coverage falls and errors stay small. Our type coverage is 100% by construction, so only relationships are informative.

## 5. Repairs (paper Tables 6-7, Fig. 8), k=3
Paper: precision ~1.0 (0.95-1.0); recall 0.11-0.97, driven by KB coverage; F-measure stabilises at k=1 (Yago) / k=3 (DBpedia).
| KB coverage | worker accuracy | max repair cost | repair P | repair R | F@1 | F@3 | F@9 |
|---|---|---|---|---|---|---|---|
| 0.6 | 1.0 | none | 0.55 | 0.50 | 0.51 | 0.52 | 0.52 |
| 0.6 | 1.0 | 1 | 0.91 | 0.50 | 0.62 | 0.63 | 0.64 |
| 0.6 | 0.9 | 1 | 0.81 | 0.49 | 0.58 | 0.59 | 0.60 |
| 0.8 | 1.0 | none | 0.76 | 0.73 | 0.72 | 0.75 | 0.75 |
| 0.8 | 1.0 | 1 | 0.95 | 0.73 | 0.79 | 0.82 | 0.82 |
| 0.8 | 0.9 | 1 | 0.91 | 0.72 | 0.77 | 0.80 | 0.80 |
| 0.9 | 1.0 | none | 0.87 | 0.85 | 0.82 | 0.86 | 0.87 |
| 0.9 | 1.0 | 1 | 0.97 | 0.85 | 0.86 | 0.90 | 0.91 |
| 0.9 | 0.9 | 1 | 0.94 | 0.84 | 0.84 | 0.88 | 0.89 |

Trend check: recall rises with KB coverage and F saturates by k=3. Precision is the gap: following the paper's ranking with no cap, precision is well below the paper's ~1.0, because when the true instance graph is missing from the incomplete KB the only candidates left are expensive, unrelated ones. Capping repairs at one changed cell recovers precision (our injected errors are single-cell, so the cap is tuned to our data and is NOT in the paper). Noisy workers (0.9) add false-positive error flags and lower precision further; the paper's expert students show no such drop.

## Not comparable
- Pattern discovery on real tables with 374K (Yago) or 865 (DBpedia) types, runtime tables, and the PGM/MaxLike baselines: not reproduced.
- Absolute numbers throughout: different data, KB, and crowd.
