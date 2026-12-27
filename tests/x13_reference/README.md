# X-13ARIMA-SEATS reference cases

Ten monthly and quarterly series, run through X-13ARIMA-SEATS, so
that anyone can check that `seasadj` agrees with it where both apply. X-13 is
an independent program, unlike the Fortran90 implementation behind the
[public golden cases](../golden_public/README.md).

## Cases

`h` (Henderson terms of the trends of parts B, C and D and of the final trend),
the seasonal moving average (3x3, 3x5 or 3x9) and the number of MSR passes are
the automatic choices X-13 made.

| Case | period | model | starts | n + forecast | h | seasonal MA | MSR passes |
|---|---|---|---|---|---|---|---|
| `X1_period12_multiplicative` | 12 | multiplicative | July | 150 + 12 | 13, 13, 13, 13 | 3x5 | 3 |
| `X2_period12_additive` | 12 | additive | January | 180 | 13, 23, 23, 23 | 3x5 | 1 |
| `X3_period12_log` | 12 | log | January | 144 + 12 | 9, 9, 9, 9 | 3x3 | 1 |
| `X4_period12_short_3x9` | 12 | multiplicative | January | 106 | 13, 13, 13, 13 | 3x9 | 1 |
| `X5_period4_multiplicative` | 4 | multiplicative | third quarter | 78 | 5, 7, 7, 7 | 3x5 | 1 |
| `X6_period4_additive` | 4 | additive | first quarter | 88 | 5, 5, 5, 5 | 3x3 | 1 |
| `X7_period12_replaced_trend` | 12 | multiplicative | April | 120 + 12 | 13, 13, 13, 13 (fixed) | 3x5 | 1 |
| `X8_period12_log_replaced_trend` | 12 | log | February | 119 + 12 | 13, 23, 23, 23 | 3x9 | 1 |
| `X9_period4_replaced_trend` | 4 | multiplicative | first quarter | 32 | 5, 7, 5, 7 | 3x9 | 1 |
| `X10_period4_log_replaced_trend` | 4 | log | first quarter | 61 + 4 | 5, 7, 7, 7 | 3x9 | 1 |

In `X7` to `X10` the trend has values that are zero or negative, which both
programs replace from the nearest positive ones: in C7, D7 and D12 of `X7`, D7
and D12 of `X9`, and D12 of `X8` and `X10`. `X7` ends with a step to 25 times
the level, in `X8` and `X10` one month or quarter is 30 or 20 times the others,
and `X9` is a short series of whole numbers. `X7` and `X9` are run with
`ic_ratio_method="x13"`, the formula X-13 uses for the I/C ratio.

The series are artificial and describe nothing real. In `X1` to `X6` the random
seeds (and the noise of `X1`) were chosen before any comparison with the X-13 results, so that
the cases cover all these filters and every choice is clear: each I/C ratio
(for period 4 the tripled one) and each MSR is at least 0.15 away from the
nearest threshold, and no deviation is within 1e-6 of the upper sigma limit.
The settings of `X7`, `X8` and `X10` were chosen among several tries for clear
choices of X-13 (the same distance from the thresholds, where they decide) and
so that no 13-term filter is chosen after a 9- or 23-term one: X-13 then keeps
the end weights of the earlier filter, which `seasadj` does not follow.

Each case folder holds:

- `in.dat`, `X?.spc` — the series and the spec file;
- `X?.b17`, `.c17`, `.d10`, `.d11`, `.d12`, `.d13` — tables saved by X-13: the
  weights of the irregular in parts B and C, the final seasonal factors,
  adjusted series, trend-cycle and irregular;
- `X?.fct` (`X1`, `X3`, `X7`, `X8`, `X10`) — the forecasts X-13 made. The test passes them to
  `decompose()`, because `seasadj` does not forecast;
- `choices.json` — Henderson terms, I/C ratios, seasonal moving average and the
  MSR of every pass, taken from the printed output of X-13, which is not
  included. For period 4 X-13 prints the I/C ratio before it is tripled.

## How the reference results were made

X-13ARIMA-SEATS Version 1.1 Build 62 (the ASCII version for Windows), from the
U.S. Census Bureau:
<https://www.census.gov/data/software/x13as.X-13ARIMA-SEATS.html>. The program
is not included here.

Settings: `seasonalma=msr`, `sigmalim=(1.5 2.5)` and the default (automatic)
Henderson filter (`trendma=13` in `X7`); `mode` is `mult`, `add` or `logadd`.
The series with forecasts are extended by them, from an ARIMA (0 1 1)(0 1 1)
model of the logs.
There is no outlier detection and no calendar adjustment.

To check or remake the files, from the top folder of the repository:

```bash
python tests/x13_reference/generate.py --check               # series and specs
python tests/x13_reference/run_x13.py PATH_TO_X13AS --check  # results of X-13
```

Without `--check` the files are written again. Another build or platform of
X-13 may differ in the last digits, which `--check` reports.
To run one case by hand, copy its `in.dat` and `X1.spc` to an empty folder and
run `x13as X1` there.

## What is compared

`tests/test_x13_reference.py` runs `decompose()` on every series, with the same
limits on every platform:

- D10 to D13: relative difference at most 1e-10. For the additive model the
  difference is divided by the mean of the observations, because its seasonal
  and irregular components are close to zero;
- the weights B17 and C17: absolute difference at most 1e-10;
- Henderson terms, seasonal moving average and number of MSR passes: equal;
- I/C ratios and the last MSR: equal to the two decimals X-13 prints;
- the trends with replaced values: the same as in the warnings of X-13.

Only the observed periods are compared.

```bash
python -m pytest tests/test_x13_reference.py -v   # pass / fail
python tests/test_x13_reference.py                # largest difference per table
```
