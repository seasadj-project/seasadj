# X-13ARIMA-SEATS reference cases

Six synthetic monthly and quarterly series, run through X-13ARIMA-SEATS, so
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

The series are artificial and describe nothing real. The random seeds (and the
noise of `X1`) were chosen before any comparison with the X-13 results, so that
the cases cover all these filters and every choice is clear: each I/C ratio
(for period 4 the tripled one) and each MSR is at least 0.15 away from the
nearest threshold, and no deviation is within 1e-6 of the upper sigma limit.

Each case folder holds:

- `in.dat`, `X?.spc` — the series and the spec file;
- `X?.b17`, `.c17`, `.d10`, `.d11`, `.d12`, `.d13` — tables saved by X-13: the
  weights of the irregular in parts B and C, the final seasonal factors,
  adjusted series, trend-cycle and irregular;
- `X?.fct` (`X1`, `X3`) — the forecasts X-13 made. The test passes them to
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
Henderson filter; `mode` is `mult`, `add` or `logadd`. `X1` and `X3` are
extended by twelve forecasts from an ARIMA (0 1 1)(0 1 1) model of the logs.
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
- I/C ratios and the last MSR: equal to the two decimals X-13 prints.

Only the observed periods are compared.

```bash
python -m pytest tests/test_x13_reference.py -v   # pass / fail
python tests/test_x13_reference.py                # largest difference per table
```
