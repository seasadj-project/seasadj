# Public golden cases

Six synthetic series, run through the Fortran90 reference implementation of
the method, so that anyone can check that `seasadj` reproduces its output.

## Cases

The last five columns are the automatic choices the Fortran program made.
`h` is the number of Henderson terms (second pass, third pass), `I/T` the ratio
that selected it, `swm` the seasonal moving average (3 = 3x3, 5 = 3x5,
9 = 3x9), `MSR` the moving seasonality ratio and `count` the number of
undecided MSR attempts (6 = none decided, 3x5 used by default).

| Case | period | model | n + forecast | prior adjustment | other settings | h | I/T | swm | MSR | count |
|---|---|---|---|---|---|---|---|---|---|---|
| `P1_period7_multiplicative` | 7 | multiplicative | 728 + 21 | holiday, AO, LS | first position 3 | 23, 23 | 5.58, 6.04 | 5 | 3.69 | 0 |
| `P2_period7_log` | 7 | log | 728 + 14 | holiday, AO, LS | seasonal MA 3x5 | 13, 13 | 3.23, 3.20 | 9 | 6.94 | 0 |
| `P3_period12_multiplicative` | 12 | multiplicative | 240 | none | no extreme-value replacement | 9, 9 | 0.40, 0.40 | 3 | 1.82 | 0 |
| `P4_period12_additive` | 12 | additive | 192 + 12 | holiday, AO, LS | first position 4 | 13, 13 | 1.62, 1.64 | 5 | 3.04 | 6 |
| `P5_period24_log` | 24 | log | 1008 | none | | 23, 23 | 6.19, 6.17 | 9 | 7.27 | 0 |
| `P6_period5_additive` | 5 | additive | 520 | none | seasonal MA 3x9, first position 2 | 9, 9 | 0.50, 0.47 | 5 | 3.95 | 0 |

Together they reach all three Henderson filters, all three seasonal moving
averages and the MSR retries. Every ratio is at least 0.15 away from the
nearest threshold, so a difference in the last bits cannot change a choice.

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

Fortran90 reference implementation Ver16_00, compiled with gfortran 16.1.0
(MSYS2) with `-static` and no optimization options, run on Windows x86-64. A
second build with `-fcheck=bounds` produced identical output files for all six
cases. The Fortran source is not published.

## What is compared

`tests/test_golden_public.py` runs every case through the file mode
(`seasadj.run()`) and through `decompose()`.

On every platform:

- the 18 series files (`o01`, `o07`–`o19`, `o22`–`o25`) agree within
  `|a − b| ≤ 1e-10 + 1e-10·|b|`; padding values and weights of 1.0 exactly;
- the discrete choices (numbers of replaced SI ratios, Henderson terms,
  seasonal moving average, MSR count) agree exactly.

On Windows the series must also be **bit-identical**. The computation is
almost entirely basic arithmetic and square roots, which IEEE 754 rounds the
same way everywhere, but `exp`, `log` and `pow` come from the operating
system's math library and may differ in the last bit between platforms.

## Running

```bash
python -m pytest tests/test_golden_public.py -v   # pass / fail
python tests/test_golden_public.py                # bit-identity report per case
```
