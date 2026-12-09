# Stress test against stronger adversaries

20 seeds x 2 synthetic tables per cell; means with 95% CI over seeds. Platform view (all questions pooled) unless stated.

Adversaries: **L0** weak linkage (what earlier results used) | **L1** deep linkage | **K0** KB-only (knows every identity, ignores the questions) | **K1** inference-aware (questions + KB along the schema). KB models: **full** = KB holds 80% of all facts, sensitive ones included | **priv** = facts about the table's individuals removed, general world knowledge kept.

'Gain' = K1 minus K0 with the same KB: the part of the adversary's accuracy attributable to the questions. Blind-guess accuracy is the no-information floor.


## Setup A: last column sensitive

Reference levels: blind 0.082 | K0 full-KB 0.803 | K0 private-KB 0.082

| configuration | detection recall | L0 leak over blind | K1 (private KB) leak over blind | **gain over KB-only, private KB** | gain over KB-only, full KB | K1 private-KB gain: 1 worker | 5 colluding | 20 (platform) |
|---|---|---|---|---|---|---|---|---|
| plain KATARA | 0.995 | 0.570 ± 0.014 | 0.588 ± 0.013 | **0.588 ± 0.013** | 0.162 ± 0.013 | 0.137 | 0.421 | 0.588 |
| mask context | 0.995 | 0.330 ± 0.019 | 0.406 ± 0.014 | **0.406 ± 0.014** | 0.154 ± 0.014 | 0.086 | 0.272 | 0.406 |
| minimal context | 0.995 | 0.200 ± 0.012 | 0.234 ± 0.012 | **0.234 ± 0.012** | 0.148 ± 0.016 | 0.035 | 0.139 | 0.234 |
| mask + skip pattern | 0.995 | 0.237 ± 0.012 | 0.353 ± 0.009 | **0.353 ± 0.009** | 0.153 ± 0.014 | 0.064 | 0.229 | 0.353 |
| mask + skip annotation | 0.725 | 0.143 ± 0.017 | 0.269 ± 0.013 | **0.269 ± 0.013** | 0.061 ± 0.009 | 0.048 | 0.187 | 0.269 |
| mask + skip both | 0.723 | 0.000 ± 0.000 | 0.191 ± 0.010 | **0.191 ± 0.010** | 0.049 ± 0.007 | 0.039 | 0.125 | 0.191 |
| hard budget 10 | 0.897 | 0.470 ± 0.010 | 0.491 ± 0.012 | **0.491 ± 0.012** | 0.106 ± 0.012 | 0.090 | 0.322 | 0.491 |
| mask + skip pattern + hard 10 | 0.995 | 0.233 ± 0.011 | 0.349 ± 0.012 | **0.349 ± 0.012** | 0.151 ± 0.015 | 0.064 | 0.226 | 0.349 |
| minimal + skip annotation | 0.725 | 0.003 ± 0.003 | 0.054 ± 0.010 | **0.054 ± 0.010** | 0.021 ± 0.004 | 0.007 | 0.032 | 0.054 |
| minimal + skip both | 0.723 | 0.000 ± 0.000 | 0.053 ± 0.010 | **0.053 ± 0.010** | 0.020 ± 0.004 | 0.007 | 0.034 | 0.053 |

## Setup B: column 1 sensitive

Reference levels: blind 0.021 | K0 full-KB 0.787 | K0 private-KB 0.021

| configuration | detection recall | L0 leak over blind | K1 (private KB) leak over blind | **gain over KB-only, private KB** | gain over KB-only, full KB | K1 private-KB gain: 1 worker | 5 colluding | 20 (platform) |
|---|---|---|---|---|---|---|---|---|
| plain KATARA | 0.995 | 0.616 ± 0.016 | 0.631 ± 0.015 | **0.631 ± 0.015** | 0.177 ± 0.012 | 0.127 | 0.448 | 0.631 |
| mask context | 0.995 | 0.412 ± 0.016 | 0.551 ± 0.013 | **0.551 ± 0.013** | 0.178 ± 0.012 | 0.114 | 0.386 | 0.551 |
| minimal context | 0.995 | 0.294 ± 0.014 | 0.321 ± 0.014 | **0.321 ± 0.014** | 0.157 ± 0.013 | 0.054 | 0.197 | 0.321 |
| mask + skip pattern | 0.995 | 0.264 ± 0.014 | 0.400 ± 0.014 | **0.400 ± 0.014** | 0.155 ± 0.017 | 0.079 | 0.272 | 0.400 |
| mask + skip annotation | 0.778 | 0.191 ± 0.005 | 0.423 ± 0.011 | **0.423 ± 0.011** | 0.084 ± 0.008 | 0.079 | 0.280 | 0.423 |
| mask + skip both | 0.780 | 0.000 ± 0.000 | 0.223 ± 0.014 | **0.223 ± 0.014** | 0.048 ± 0.009 | 0.050 | 0.161 | 0.223 |
| hard budget 10 | 0.938 | 0.496 ± 0.009 | 0.511 ± 0.010 | **0.511 ± 0.010** | 0.117 ± 0.012 | 0.098 | 0.340 | 0.511 |
| mask + skip pattern + hard 10 | 0.998 | 0.267 ± 0.013 | 0.400 ± 0.015 | **0.400 ± 0.015** | 0.159 ± 0.014 | 0.077 | 0.272 | 0.400 |
| minimal + skip annotation | 0.778 | 0.108 ± 0.004 | 0.147 ± 0.007 | **0.147 ± 0.007** | 0.002 ± 0.007 | 0.026 | 0.097 | 0.147 |
| minimal + skip both | 0.780 | 0.000 ± 0.000 | 0.037 ± 0.006 | **0.037 ± 0.006** | 0.007 ± 0.005 | 0.006 | 0.022 | 0.037 |

## Setup C: last two columns sensitive

Reference levels: blind 0.102 | K0 full-KB 0.764 | K0 private-KB 0.102

| configuration | detection recall | L0 leak over blind | K1 (private KB) leak over blind | **gain over KB-only, private KB** | gain over KB-only, full KB | K1 private-KB gain: 1 worker | 5 colluding | 20 (platform) |
|---|---|---|---|---|---|---|---|---|
| plain KATARA | 0.995 | 0.555 ± 0.012 | 0.580 ± 0.013 | **0.580 ± 0.013** | 0.189 ± 0.006 | 0.129 | 0.421 | 0.580 |
| mask context | 0.995 | 0.308 ± 0.015 | 0.393 ± 0.012 | **0.393 ± 0.012** | 0.182 ± 0.006 | 0.073 | 0.261 | 0.393 |
| minimal context | 0.995 | 0.173 ± 0.008 | 0.229 ± 0.010 | **0.229 ± 0.010** | 0.158 ± 0.007 | 0.031 | 0.135 | 0.229 |
| mask + skip pattern | 0.995 | 0.185 ± 0.007 | 0.288 ± 0.008 | **0.288 ± 0.008** | 0.173 ± 0.006 | 0.044 | 0.171 | 0.288 |
| mask + skip annotation | 0.463 | 0.144 ± 0.018 | 0.257 ± 0.014 | **0.257 ± 0.014** | 0.080 ± 0.008 | 0.046 | 0.180 | 0.257 |
| mask + skip both | 0.468 | 0.000 ± 0.000 | 0.127 ± 0.007 | **0.127 ± 0.007** | 0.056 ± 0.005 | 0.022 | 0.081 | 0.127 |
| hard budget 10 | 0.585 | 0.238 ± 0.006 | 0.285 ± 0.007 | **0.285 ± 0.007** | 0.091 ± 0.008 | 0.052 | 0.186 | 0.285 |
| mask + skip pattern + hard 10 | 0.950 | 0.165 ± 0.007 | 0.271 ± 0.010 | **0.271 ± 0.010** | 0.162 ± 0.007 | 0.043 | 0.164 | 0.271 |
| minimal + skip annotation | 0.463 | 0.000 ± 0.000 | 0.070 ± 0.007 | **0.070 ± 0.007** | 0.052 ± 0.005 | 0.010 | 0.041 | 0.070 |
| minimal + skip both | 0.468 | 0.000 ± 0.000 | 0.070 ± 0.007 | **0.070 ± 0.007** | 0.051 ± 0.005 | 0.011 | 0.041 | 0.070 |
