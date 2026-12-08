# Disclosure experiments

## A. Question design: how much context and how many tuples are shown (no accuracy penalty assumed)
| context | kt | q | pattern precision | pattern Q | annotation Q | adversary acc.: mean worker | worst worker | platform | blind guess |
|---|---|---|---|---|---|---|---|---|---|
| all | 1 | 1 | 0.980 | 3.0 | 84.7 | 0.111 | 0.143 | 0.289 | 0.079 |
| all | 1 | 3 | 1.000 | 9.0 | 85.0 | 0.118 | 0.155 | 0.327 | 0.079 |
| all | 1 | 5 | 1.000 | 15.0 | 85.0 | 0.126 | 0.164 | 0.366 | 0.079 |
| all | 3 | 1 | 0.991 | 3.0 | 85.0 | 0.117 | 0.162 | 0.330 | 0.079 |
| all | 3 | 3 | 1.000 | 9.0 | 85.1 | 0.140 | 0.194 | 0.430 | 0.079 |
| all | 3 | 5 | 1.000 | 15.0 | 85.2 | 0.162 | 0.239 | 0.524 | 0.079 |
| all | 5 | 1 | 0.983 | 3.0 | 88.2 | 0.126 | 0.189 | 0.370 | 0.079 |
| all | 5 | 3 | 1.000 | 9.0 | 85.1 | 0.163 | 0.258 | 0.538 | 0.079 |
| all | 5 | 5 | 1.000 | 15.0 | 85.0 | 0.200 | 0.307 | 0.641 | 0.079 |
| minimal | 1 | 1 | 0.980 | 3.0 | 84.7 | 0.107 | 0.136 | 0.271 | 0.079 |
| minimal | 1 | 3 | 1.000 | 9.0 | 85.0 | 0.107 | 0.134 | 0.271 | 0.079 |
| minimal | 1 | 5 | 1.000 | 15.0 | 85.0 | 0.107 | 0.138 | 0.271 | 0.079 |
| minimal | 3 | 1 | 0.991 | 3.0 | 85.0 | 0.107 | 0.137 | 0.271 | 0.079 |
| minimal | 3 | 3 | 1.000 | 9.0 | 85.1 | 0.107 | 0.139 | 0.271 | 0.079 |
| minimal | 3 | 5 | 1.000 | 15.0 | 85.2 | 0.107 | 0.136 | 0.271 | 0.079 |
| minimal | 5 | 1 | 0.983 | 3.0 | 88.2 | 0.107 | 0.135 | 0.271 | 0.079 |
| minimal | 5 | 3 | 1.000 | 9.0 | 85.1 | 0.107 | 0.138 | 0.271 | 0.079 |
| minimal | 5 | 5 | 1.000 | 15.0 | 85.0 | 0.107 | 0.142 | 0.271 | 0.079 |

## B. Hypothetical accuracy cost of removing context (ASSUMPTION, not measured)
Workers shown only the asked columns might answer less accurately. The penalty is subtracted from per-worker accuracy on pattern questions only; the values are illustrative, not estimates.
| penalty | q | pattern precision (minimal context) | pattern precision (all context) |
|---|---|---|---|
| 0.00 | 1 | 0.983 | 0.983 |
| 0.00 | 3 | 1.000 | 1.000 |
| 0.00 | 5 | 1.000 | 1.000 |
| 0.15 | 1 | 0.952 | 0.983 |
| 0.15 | 3 | 0.983 | 1.000 |
| 0.15 | 5 | 1.000 | 1.000 |
| 0.30 | 1 | 0.911 | 0.983 |
| 0.30 | 3 | 0.946 | 1.000 |
| 0.30 | 5 | 0.974 | 1.000 |

## C. Pool size (how widely questions are spread)
| pool size | adversary acc.: mean worker | worst worker | platform |
|---|---|---|---|
| 5 | 0.479 | 0.548 | 0.645 |
| 20 | 0.200 | 0.307 | 0.641 |
| 80 | 0.111 | 0.221 | 0.649 |
