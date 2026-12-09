# Privacy-utility tradeoff study

30 seeds x 2 synthetic tables per cell, 20 workers, 3 per question. Leakage = adversary accuracy minus blind-guess accuracy; values are means with 95% CI. 'Pareto' marks configurations no other configuration beats on both platform leakage and detection recall.

Sensitive-column setups: **A** = last column sensitive; **B** = column 1 sensitive; **C** = last two columns sensitive.


## Setup A: last column sensitive

| # | configuration | platform leakage | worst-worker leakage | detection recall | detection F1 | pattern precision | questions | Pareto |
|---|---|---|---|---|---|---|---|---|
| 1 | plain KATARA | 0.574 ± 0.011 | 0.236 ± 0.011 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 2 | mask context | 0.333 ± 0.014 | 0.113 ± 0.010 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 3 | minimal context | 0.204 ± 0.010 | 0.062 ± 0.004 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 | yes |
| 4 | skip annotation | 0.492 ± 0.009 | 0.213 ± 0.009 | 0.702 ± 0.040 | 0.770 | 1.000 | 64.7 |  |
| 5 | mask + skip pattern | 0.241 ± 0.011 | 0.062 ± 0.005 | 0.997 ± 0.005 | 0.917 | 1.000 | 98.8 |  |
| 6 | mask + skip annotation | 0.140 ± 0.014 | 0.067 ± 0.006 | 0.702 ± 0.040 | 0.770 | 1.000 | 64.7 |  |
| 7 | mask + skip both | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.698 ± 0.039 | 0.768 | 1.000 | 61.6 | yes |
| 8 | minimal + skip annotation | 0.003 ± 0.002 | 0.000 ± 0.000 | 0.702 ± 0.040 | 0.770 | 1.000 | 64.7 | yes |
| 9 | balanced only | 0.584 ± 0.009 | 0.129 ± 0.003 | 0.997 ± 0.005 | 0.916 | 1.000 | 101.9 |  |
| 10 | hard budget 20 | 0.584 ± 0.009 | 0.129 ± 0.003 | 0.997 ± 0.005 | 0.916 | 1.000 | 101.9 |  |
| 11 | hard budget 10 | 0.468 ± 0.009 | 0.092 ± 0.003 | 0.892 ± 0.019 | 0.876 | 1.000 | 85.5 |  |
| 12 | hard budget 5 | 0.241 ± 0.005 | 0.049 ± 0.002 | 0.768 ± 0.031 | 0.807 | 0.999 | 65.0 |  |
| 13 | mask + hard 10 | 0.326 ± 0.012 | 0.064 ± 0.004 | 0.983 ± 0.011 | 0.910 | 1.000 | 100.4 |  |
| 14 | mask + skip pattern + hard 10 | 0.240 ± 0.011 | 0.046 ± 0.003 | 0.997 ± 0.005 | 0.914 | 1.000 | 98.8 |  |
| 15 | mask + skip pattern + hard 5 | 0.203 ± 0.008 | 0.040 ± 0.003 | 0.968 ± 0.012 | 0.902 | 1.000 | 92.8 | yes |

## Setup B: column 1 sensitive

| # | configuration | platform leakage | worst-worker leakage | detection recall | detection F1 | pattern precision | questions | Pareto |
|---|---|---|---|---|---|---|---|---|
| 1 | plain KATARA | 0.621 ± 0.013 | 0.252 ± 0.010 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 2 | mask context | 0.412 ± 0.012 | 0.140 ± 0.007 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 3 | minimal context | 0.295 ± 0.012 | 0.108 ± 0.005 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 4 | skip annotation | 0.531 ± 0.010 | 0.231 ± 0.008 | 0.792 ± 0.029 | 0.829 | 1.000 | 67.3 |  |
| 5 | mask + skip pattern | 0.260 ± 0.012 | 0.066 ± 0.004 | 0.993 ± 0.006 | 0.917 | 1.000 | 96.9 | yes |
| 6 | mask + skip annotation | 0.193 ± 0.004 | 0.089 ± 0.006 | 0.792 ± 0.029 | 0.829 | 1.000 | 67.3 |  |
| 7 | mask + skip both | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.790 ± 0.029 | 0.829 | 1.000 | 62.2 | yes |
| 8 | minimal + skip annotation | 0.110 ± 0.003 | 0.059 ± 0.004 | 0.792 ± 0.029 | 0.829 | 1.000 | 67.3 | yes |
| 9 | balanced only | 0.618 ± 0.010 | 0.135 ± 0.002 | 0.997 ± 0.005 | 0.916 | 1.000 | 101.9 |  |
| 10 | hard budget 20 | 0.618 ± 0.010 | 0.135 ± 0.002 | 0.997 ± 0.005 | 0.916 | 1.000 | 101.9 |  |
| 11 | hard budget 10 | 0.500 ± 0.008 | 0.100 ± 0.002 | 0.942 ± 0.016 | 0.897 | 1.000 | 86.9 |  |
| 12 | hard budget 5 | 0.259 ± 0.005 | 0.050 ± 0.001 | 0.843 ± 0.028 | 0.855 | 0.998 | 66.9 |  |
| 13 | mask + hard 10 | 0.408 ± 0.011 | 0.077 ± 0.002 | 0.997 ± 0.005 | 0.915 | 1.000 | 101.7 |  |
| 14 | mask + skip pattern + hard 10 | 0.264 ± 0.012 | 0.049 ± 0.002 | 0.998 ± 0.003 | 0.917 | 1.000 | 97.0 | yes |
| 15 | mask + skip pattern + hard 5 | 0.229 ± 0.008 | 0.043 ± 0.002 | 0.972 ± 0.015 | 0.904 | 1.000 | 91.8 | yes |

## Setup C: last two columns sensitive

| # | configuration | platform leakage | worst-worker leakage | detection recall | detection F1 | pattern precision | questions | Pareto |
|---|---|---|---|---|---|---|---|---|
| 1 | plain KATARA | 0.557 ± 0.010 | 0.225 ± 0.010 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 2 | mask context | 0.307 ± 0.011 | 0.090 ± 0.007 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 |  |
| 3 | minimal context | 0.173 ± 0.006 | 0.041 ± 0.002 | 0.997 ± 0.005 | 0.919 | 1.000 | 101.9 | yes |
| 4 | skip annotation | 0.488 ± 0.009 | 0.204 ± 0.007 | 0.455 ± 0.038 | 0.587 | 1.000 | 41.2 |  |
| 5 | mask + skip pattern | 0.184 ± 0.006 | 0.041 ± 0.002 | 0.997 ± 0.005 | 0.917 | 1.000 | 96.3 |  |
| 6 | mask + skip annotation | 0.141 ± 0.014 | 0.053 ± 0.006 | 0.455 ± 0.038 | 0.587 | 1.000 | 41.2 |  |
| 7 | mask + skip both | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.460 ± 0.041 | 0.595 | 1.000 | 35.6 | yes |
| 8 | minimal + skip annotation | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.455 ± 0.038 | 0.587 | 1.000 | 41.2 |  |
| 9 | balanced only | 0.559 ± 0.009 | 0.121 ± 0.003 | 0.997 ± 0.005 | 0.916 | 1.000 | 101.9 |  |
| 10 | hard budget 20 | 0.454 ± 0.005 | 0.091 ± 0.002 | 0.812 ± 0.036 | 0.834 | 1.000 | 77.2 |  |
| 11 | hard budget 10 | 0.238 ± 0.005 | 0.046 ± 0.002 | 0.590 ± 0.042 | 0.689 | 1.000 | 48.0 |  |
| 12 | hard budget 5 | 0.091 ± 0.004 | 0.019 ± 0.001 | 0.757 ± 0.033 | 0.802 | 1.000 | 56.1 | yes |
| 13 | mask + hard 10 | 0.228 ± 0.006 | 0.044 ± 0.002 | 0.828 ± 0.024 | 0.831 | 1.000 | 78.3 |  |
| 14 | mask + skip pattern + hard 10 | 0.164 ± 0.006 | 0.032 ± 0.002 | 0.950 ± 0.017 | 0.889 | 1.000 | 88.9 | yes |
| 15 | mask + skip pattern + hard 5 | 0.095 ± 0.004 | 0.019 ± 0.001 | 0.753 ± 0.032 | 0.792 | 1.000 | 66.1 |  |

## Do the conclusions hold across sensitive-column choices?

Platform leakage / detection recall for key configurations (means over 30 seeds).

| configuration | setup A | setup B | setup C |
|---|---|---|---|
| plain KATARA | 0.574 / 0.997 | 0.621 / 0.997 | 0.557 / 0.997 |
| mask context | 0.333 / 0.997 | 0.412 / 0.997 | 0.307 / 0.997 |
| minimal context | 0.204 / 0.997 | 0.295 / 0.997 | 0.173 / 0.997 |
| skip annotation | 0.492 / 0.702 | 0.531 / 0.792 | 0.488 / 0.455 |
| mask + skip pattern | 0.241 / 0.997 | 0.260 / 0.993 | 0.184 / 0.997 |
| mask + skip annotation | 0.140 / 0.702 | 0.193 / 0.792 | 0.141 / 0.455 |
| mask + skip both | 0.000 / 0.698 | 0.000 / 0.790 | 0.000 / 0.460 |
| minimal + skip annotation | 0.003 / 0.702 | 0.110 / 0.792 | 0.000 / 0.455 |
| balanced only | 0.584 / 0.997 | 0.618 / 0.997 | 0.559 / 0.997 |
| hard budget 20 | 0.584 / 0.997 | 0.618 / 0.997 | 0.454 / 0.812 |
| hard budget 10 | 0.468 / 0.892 | 0.500 / 0.942 | 0.238 / 0.590 |
| hard budget 5 | 0.241 / 0.768 | 0.259 / 0.843 | 0.091 / 0.757 |
| mask + hard 10 | 0.326 / 0.983 | 0.408 / 0.997 | 0.228 / 0.828 |
| mask + skip pattern + hard 10 | 0.240 / 0.997 | 0.264 / 0.998 | 0.164 / 0.950 |
| mask + skip pattern + hard 5 | 0.203 / 0.968 | 0.229 / 0.972 | 0.095 / 0.753 |
