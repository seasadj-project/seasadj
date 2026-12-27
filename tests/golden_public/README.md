# Public golden cases

Eight synthetic series, run through the Fortran90 reference implementation of
the method, so that anyone can check that `seasadj` reproduces its output.

## Cases

The last five columns are the automatic choices the Fortran program made.
`h` is the number of Henderson terms and `I/T` the ratio behind it, each for
the trends of parts B, C and D and the final trend (for period 4 the ratio is
the tripled one). `swm` is the seasonal moving average (3 = 3x3, 5 = 3x5,
9 = 3x9), `MSR` the last moving seasonality ratio and `count` the number of
undecided MSR attempts; each one drops the last cycle, and 3x5 is used when
fewer than five cycles are left.

| Case | period | model | n + forecast | prior adjustment | other settings | h | I/T | swm | MSR | count |
|---|---|---|---|---|---|---|---|---|---|---|
| `P1_period7_multiplicative` | 7 | multiplicative | 728 + 21 | holiday, AO, LS | first position 3 | 13, 23, 23, 23 | 5.66, 4.24, 4.66, 5.36 | 5 | 4.52 | 0 |
| `P2_period7_log` | 7 | log | 728 + 14 | holiday, AO, LS | seasonal MA 3x5 | 13, 13, 13, 13 | 3.23, 2.63, 2.45, 2.43 | 9 | 8.98 | 0 |
| `P3_period12_multiplicative` | 12 | multiplicative | 240 | none | no extreme-value replacement | 9, 9, 9, 9 | 0.40, 0.40, 0.40, 0.40 | 3 | 2.02 | 0 |
| `P4_period12_additive` | 12 | additive | 192 + 12 | holiday, AO, LS | first position 4 | 13, 9, 9, 9 | 1.50, 0.71, 0.71, 0.82 | 5 | 3.20 | 11 |
| `P5_period24_log` | 24 | log | 1008 | none | | 13, 23, 23, 23 | 6.15, 5.10, 5.73, 5.76 | 9 | 8.87 | 0 |
| `P6_period5_additive` | 5 | additive | 520 | none | seasonal MA 3x9, first position 2, Henderson filter fixed at 13 terms | 13, 13, 13, 13 | 0.49, 0.33, 0.30, 0.26 | 5 | 4.75 | 0 |
| `P7_period4_multiplicative` | 4 | multiplicative | 63 + 8 | none | first position 2 | 5, 7, 7, 7 | 4.62, 4.60, 4.54, 5.19 | 5 | 4.99 | 2 |
| `P8_period12_short_3x9` | 12 | multiplicative | 108 | none | | 13, 13, 13, 13 | 2.31, 1.71, 1.63, 1.79 | 9 | 8.90 | 0 |

Together they reach all five Henderson filters, the limit of 13 terms in part
B, all three seasonal moving averages, MSR retries that end in a choice (`P7`)
and retries that run out of cycles (`P4`). In `P8` some extreme SI ratios have
fewer than four full-weight ratios at their cycle position.
Every I/T and every MSR, including
those of the undecided attempts, is at least 0.15 away from the nearest
threshold, and no deviation is within 1e-6 of the upper sigma limit, so a
difference in the last bits cannot change a choice.

Each case folder holds:

- `in_data/` — the input files of the working-directory mode
  ([file formats](../../docs/file-formats.md));
- `expected/` — the output files of the Fortran program, as it wrote them;
- `console.log` — what the Fortran program printed.

## How the inputs were made

`generate.py` builds every input from a linear trend with a smooth periodic
swing, a seasonal table, pseudo-random noise from a linear congruential
generator and a few outliers. It uses only integer arithmetic and the four
floating-point operations, so it writes the same bytes on every IEEE 754
platform:

```bash
python tests/golden_public/generate.py --check
```

The data are artificial and describe nothing real. The holiday effect of the
observed period (`i04`) is `1 + coefficient × regressor` for the
multiplicative and log models, the first-order approximation of the
`exp(coefficient × regressor)` that the program applies over the forecast
extension (the generator avoids `exp`).

## How the expected outputs were made

Fortran90 reference implementation Ver17_00, compiled with gfortran 16.1.0
(MSYS2) with `-static` and no optimization options, run on Windows x86-64. A
second build with `-fcheck=bounds` produced identical output files for all eight
cases. The Fortran source is not published.

## What is compared

`tests/test_golden_public.py` runs every case through the file mode
(`seasadj.run()`) and through `decompose()`.

On every platform:

- the 23 series files (`o01`, `o07`–`o19`, `o22`–`o30`) agree within
  `|a − b| ≤ 1e-10 + 1e-10·|b|`; padding values and weights of 1.0 exactly;
- the discrete choices (numbers of replaced SI ratios and of irregular
  extremes, Henderson terms, seasonal moving average, MSR count) agree exactly.

On Windows the series must also be **bit-identical**. The computation is
almost entirely basic arithmetic and square roots, which IEEE 754 rounds the
same way everywhere, but `exp` and `log` come from the operating
system's math library and may differ in the last bit between platforms.

## Running

```bash
python -m pytest tests/test_golden_public.py -v   # pass / fail
python tests/test_golden_public.py                # bit-identity report per case
```
