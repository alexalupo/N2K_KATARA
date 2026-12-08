# Experiments for the three disclosure controls

Both synthetic tables, 100 rows, 20 workers, 3 workers per question. 'Adversary acc.' is the linkage adversary's accuracy on the sensitive column; blind guessing scores about 0.08.

## D. Worker assignment and per-worker budget (seeds 1-10)
Soft budget: exceed it if needed and count violations. Hard budget: never exceed it; what cannot be placed is not asked.

| assignment | budget | max sensitive cells any worker sees | budget violations | questions | detection recall | adversary acc.: mean worker | worst worker | platform |
|---|---|---|---|---|---|---|---|---|
| random | none | 27.4 | 0.0 | 100.0 | 0.990 | 0.200 | 0.307 | 0.641 |
| balanced | none | 13.8 | 0.0 | 100.0 | 0.995 | 0.186 | 0.206 | 0.650 |
| balanced + soft 10 | 10 | 13.8 | 66.7 | 100.0 | 0.995 | 0.186 | 0.206 | 0.650 |
| balanced + hard 20 | 20 | 13.8 | 0.0 | 100.0 | 0.995 | 0.186 | 0.206 | 0.650 |
| balanced + hard 10 | 10 | 10.0 | 0.0 | 83.8 | 0.900 | 0.164 | 0.170 | 0.549 |
| balanced + hard 5 | 5 | 5.0 | 0.0 | 64.2 | 0.780 | 0.121 | 0.130 | 0.323 |

Balancing alone halves the most any worker sees. A soft budget below what the pool can carry (about 14 here) changes nothing, it only counts violations. A hard budget enforces the cap and also lowers the platform total, but the price is detection recall, because pieces that cannot be placed are never verified. Small differences in detection between random and balanced come from the changed random stream, not from the control.

## E. Owner policies and context (seeds 1-10)
Policies decide what is allowed to reach the crowd. 'pattern precision @0.15' repeats the run with an ASSUMED accuracy penalty of 0.15 when all context is hidden (scaled by the fraction hidden): illustrative, not measured.

| context | pattern policy | annotation policy | pattern prec. | pattern prec. @0.15 | detection recall | detection F1 | questions | sensitive cells seen (platform) | adversary acc.: mean worker | worst | platform |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | validate_all | all | 1.000 | 1.000 | 0.990 | 0.915 | 100.0 | 0.67 | 0.200 | 0.307 | 0.641 |
| all | validate_all | skip_sensitive | 1.000 | 1.000 | 0.715 | 0.786 | 64.5 | 0.53 | 0.174 | 0.289 | 0.563 |
| all | skip_sensitive | all | 1.000 | 1.000 | 0.990 | 0.923 | 97.5 | 0.63 | 0.184 | 0.292 | 0.592 |
| all | skip_sensitive | skip_sensitive | 1.000 | 1.000 | 0.725 | 0.789 | 62.0 | 0.46 | 0.158 | 0.275 | 0.500 |
| mask_sensitive | validate_all | all | 1.000 | 1.000 | 0.990 | 0.915 | 100.0 | 0.38 | 0.125 | 0.177 | 0.390 |
| mask_sensitive | validate_all | skip_sensitive | 1.000 | 1.000 | 0.715 | 0.786 | 64.5 | 0.12 | 0.097 | 0.141 | 0.201 |
| mask_sensitive | skip_sensitive | all | 1.000 | 1.000 | 0.990 | 0.923 | 97.5 | 0.31 | 0.108 | 0.138 | 0.310 |
| mask_sensitive | skip_sensitive | skip_sensitive | 1.000 | 1.000 | 0.725 | 0.789 | 62.0 | 0.00 | 0.079 | 0.079 | 0.079 |
| minimal | validate_all | all | 1.000 | 1.000 | 0.990 | 0.915 | 100.0 | 0.38 | 0.107 | 0.142 | 0.271 |
| minimal | validate_all | skip_sensitive | 1.000 | 0.997 | 0.715 | 0.786 | 64.5 | 0.12 | 0.079 | 0.079 | 0.079 |
| minimal | skip_sensitive | all | 1.000 | 1.000 | 0.990 | 0.923 | 97.5 | 0.31 | 0.107 | 0.139 | 0.271 |
| minimal | skip_sensitive | skip_sensitive | 1.000 | 1.000 | 0.725 | 0.789 | 62.0 | 0.00 | 0.079 | 0.079 | 0.079 |

## F. Disclosure-aware scheduler (seeds 1-30)
Ordering can only help when validating a low-disclosure variable makes a sensitive one unnecessary. Context is hidden so that variables differ in what they expose; lambda=1000 is an extreme setting to test whether ordering can matter at all.

| context | top-k | scheduler | lambda | variables asked | sensitive variable asked | pattern precision | sensitive cells seen (platform) | adversary acc. (platform) |
|---|---|---|---|---|---|---|---|---|
| mask_sensitive | 5 | muvf | 0 | 2.00 | 0.00 | 1.000 | 0.322 | 0.321 |
| mask_sensitive | 5 | disclosure_aware | 3 | 2.00 | 0.00 | 1.000 | 0.322 | 0.321 |
| mask_sensitive | 5 | disclosure_aware | 1000 | 2.00 | 0.00 | 1.000 | 0.322 | 0.321 |
| mask_sensitive | 20 | muvf | 0 | 3.12 | 0.50 | 1.000 | 0.402 | 0.415 |
| mask_sensitive | 20 | disclosure_aware | 3 | 3.12 | 0.50 | 1.000 | 0.402 | 0.415 |
| mask_sensitive | 20 | disclosure_aware | 1000 | 3.12 | 0.50 | 1.000 | 0.402 | 0.415 |
| minimal | 5 | muvf | 0 | 2.00 | 0.00 | 1.000 | 0.322 | 0.285 |
| minimal | 5 | disclosure_aware | 3 | 2.00 | 0.00 | 1.000 | 0.322 | 0.285 |
| minimal | 5 | disclosure_aware | 1000 | 2.00 | 0.00 | 1.000 | 0.322 | 0.285 |
| minimal | 20 | muvf | 0 | 3.12 | 0.50 | 1.000 | 0.402 | 0.286 |
| minimal | 20 | disclosure_aware | 3 | 3.12 | 0.50 | 1.000 | 0.402 | 0.286 |
| minimal | 20 | disclosure_aware | 1000 | 3.12 | 0.50 | 1.000 | 0.402 | 0.286 |

Result: no effect on these tables. At top-k=5 the sensitive variable is pruned by coupling under either ordering; at top-k=20 nothing prunes it under either ordering. The scheduler works as designed (see tests/test_controls.py on a constructed case) but this data gives it nothing to improve, so it is implemented and unproven.

## G. Where crowd-confirmed facts go: KB overlay (4 successive batches of the `players` source, seeds 1-10)
| KB mode | annotation Q batch 1 | batch 2 | batch 3 | batch 4 | total | facts promoted to shared KB | of which from sensitive columns |
|---|---|---|---|---|---|---|---|
| shared | 94.5 | 71.8 | 56.0 | 48.5 | 270.8 | 167.5 | 84.1 |
| promote | 94.5 | 83.3 | 75.3 | 73.4 | 326.5 | 82.5 | 0.0 |
| local | 94.5 | 94.8 | 93.8 | 93.9 | 377.0 | 0.0 | 0.0 |

'shared' is KATARA as published. 'local' discards what each job learns. 'promote' keeps reuse for non-sensitive facts only.
