# File formats of the working-directory mode

`seasadj <workdir>` (and `python -m seasadj <workdir>`) runs the
Fortran-compatible **file mode**: it reads parameters and series from text
files in a working directory and writes the results to `out_data/`.

> This mode exists for compatibility with the original Fortran program, which
> uses the same files. **For new work, prefer the CSV mode
> (`seasadj data.csv --period 7`) or the `decompose()` API**; both need no
> parameter file. Use the file mode if you are migrating from the Fortran
> version, or if you need the intermediate series (`o08`–`o15` and `o22`–`o30`).

All files are plain text (UTF-8/ASCII). Numbers are read as the first
whitespace-separated token of a line; blank lines in series files are skipped;
Fortran-style exponents (`1.0D+2`) are accepted.

## 1. Directory layout

```
workdir/
├─ in_data/
│   ├─ i00_inp.dat        parameters (required)
│   ├─ i01_org_ser.dat    observed series (required)
│   ├─ i02_fct_ser.dat    forecast series        (only if B = 1)
│   ├─ i03_hol_reg.dat    holiday regression var (only if C = 1)
│   ├─ i04_hol_eff.dat    holiday effect         (only if C = 1)
│   ├─ i05_aol_eff.dat    additive-outlier effect(only if E = 1)
│   └─ i06_lvs_eff.dat    level-shift effect     (only if F = 1)
└─ out_data/              created if missing; results are written here
```

The weight tables of the moving averages are part of the package (8 files in
`src/seasadj/para/`). **A `para/` folder in the working directory is ignored**,
without a warning. Versions 1.x read it if it was there, and so does the
Fortran program; an old folder with the three-decimal tables of 1.x therefore
does no harm here.

## 2. `i00_inp.dat` — parameters

Two header lines, then **13 blocks** (A–M) and two optional ones (N and O). Each block is **two comment lines
followed by one value line**; only the value line is read (its first token),
the comment lines are skipped whatever they contain. Blocks A to M are
required, in this order.

| Block | Symbol | Meaning | Type / allowed values | `decompose()` argument (default) |
|---|---|---|---|---|
| A | `ini_o_day` | cycle position of the first observation | int, 1 … G | `first_position` (1) |
| B | `forecasting` | a forecast series is supplied in `i02` | 0 or 1 | `forecast` (None → 0) |
| C | `reg_hol` | holiday effect supplied (`i03`, `i04`) | 0 or 1 | `holiday_effect` / `holiday_regressor` (None → 0) |
| D | `hol_reg_p` | holiday regression coefficient | float | `holiday_coef` (0.0) |
| E | `reg_ao` | additive-outlier effect supplied (`i05`) | 0 or 1 | `ao_effect` (None → 0) |
| F | `reg_ls` | level-shift effect supplied (`i06`) | 0 or 1 | `ls_effect` (None → 0) |
| G | `term` | seasonal cycle length (period) | int, ≥ 2 | `period` (required) |
| H | `iwm_term` | seasonal moving average of the first seasonal factors in parts B, C and D (3x3 / 3x5 / 3x9) | 3, 5 or 9 | `seasonal_ma` (3) |
| I | `ft_o` | first observation used; kept for compatibility | 1 | `ft_o` (1) |
| J | `rep_si` | treatment of extreme values (SI ratios and irregular) | 0 or 1 | `replace_extreme` (True) |
| K | `sig_l` | lower sigma limit (checked only if J = 1) | float, > 0 | `sigma[0]` (1.5) |
| L | `sig_u` | upper sigma limit (checked only if J = 1) | float, > K | `sigma[1]` (2.5) |
| M | `model` | decomposition model | 0 multiplicative, 1 additive, 2 log | `model` (`"multiplicative"`) |
| N (optional) | `trend_ma` | Henderson trend filters | 0 automatic, 1 rule `9-13-23`, 2 rule `5-7`, or a fixed length: 5, 7, 9, 13, 23 | `trend_ma` (None → 0) |
| O (optional) | `ic_method` | formula of the I/C ratio that chooses the trend filters ([details](api.md#formula-of-the-ic-ratio)); it matters only if M = 0 | 0 standard, 1 same as X-13ARIMA-SEATS | `ic_ratio_method` (`"absolute"` → 0) |

A parameter outside its range stops the run with an error message. Blocks A to
M have no defaults: every one must be present.

**Block N** can be left out, which means 0, so files written for 1.x still
work. It counts as left out when at most one non-blank line (such as a closing
separator) follows block M. If there are more, the third line after block M is
read as the value of N, and a value that cannot be read is an error.

**Block O** (new in 2.1.0) follows block N in the same way: it can be left out,
which means 0, and counts as left out when at most one non-blank line follows
the value of N. To use it, block N must be there too; without N, block O would
be read as N. Lines after the value of O are ignored.

> **Notes after block N.** Version 2.0.0 ignored everything after the value of
> N. If your file has two or more non-blank lines there, such as notes, the
> third line after the value of N is now read as the value of O, and the run
> stops with an error if it is not a valid one. Remove these lines, or put a
> complete block O (two comment lines and the value 0) before them. Files
> without block N are read as before.

`first_position` (A) declares which cycle position the first observation has.
**It affects the result**: the five-cycle windows of the extreme-value
treatment start at position 1, and the seasonal filter is chosen from complete
cycles (see [api.md](api.md#11-arguments)). For data that start in the middle
of a cycle set A, not I; to leave out the first values, remove them from the
data files.

## 3. `i01` – `i06` — input series

One value per line.

| File | Needed when | Content | Required length |
|---|---|---|---|
| `i01_org_ser.dat` | always | observed series | at least 20 values; at least `G × (H + 3)`; at least `G × 8` if J = 1; at least 23. Apart from the first, these count the total with `i02`, which can be at most 7300 |
| `i02_fct_ser.dat` | B = 1 | forecast-extension values (e.g. from an X-13ARIMA-SEATS RegARIMA run), appended after the observed series | at least 1 |
| `i03_hol_reg.dat` | C = 1 (the file must exist) | holiday regression variable | with a forecast: observed + forecast values; its forecast-period part extends the holiday effect as `exp(D × value)` (additive model: `D × value`) |
| `i04_hol_eff.dat` | C = 1 | holiday effect for the observed period | one value per observation |
| `i05_aol_eff.dat` | E = 1 | additive-outlier effect | one value per observation |
| `i06_lvs_eff.dat` | F = 1 | level-shift effect | one value per observation |

Notes:

- When C, E or F is 0, the corresponding effect is treated as neutral and its
  file is not read.
- Every value in the series files must be a finite number: `nan` and `inf`
  are rejected, with the file name and the number of the offending value.
- During the forecast period the AO and LS effects are neutral, and the
  holiday effect is derived from `i03` and D, as above.
- **Multiplicative and log models** (M = 0 or 2): the effect files hold
  multiplicative factors near 1.0 (values the data are *divided* by; they must
  be positive), and the observed and forecast values must be strictly
  positive. **Additive model** (M = 1): the effect files hold amounts near 0.0
  (values *subtracted*), and zero/negative data are allowed. Do not mix the
  two conventions.
- The same checks apply as in `decompose()`; violations stop the run with a
  message that names the problem.

## 4. `o01` – `o30` — output series

25 files, written to `out_data/` (there is no `o02` to `o06`): one value per
line, full precision (`repr` of the double). Parts B, C and D are the three
rounds of the procedure, see [api.md](api.md#3-diagnostics). `n` = number of observations, `n_f` = number of forecast values
(0 if B = 0). For the log model (M = 2) all series are returned on the
original scale, so the multiplicative identity holds.

| File | Series | Length | `decompose()` field |
|---|---|---|---|
| `o01_org.dat` | observed | `n` | `observed` |
| `o07_adj.dat` | prior-adjusted series (after holiday/AO/LS adjustment) | `n + n_f` | `prior_adjusted` |
| `o08_TC1.dat` | first trend-cycle of part B (centred moving average) | `n + n_f` (padded) | `internals["TC1"]` |
| `o09_SI1.dat` | SI ratios from `TC1` | `n + n_f` (padded) | `internals["SI1"]` |
| `o10_S1p.dat` | first seasonal factors of part B, not normalized | `n + n_f` | `internals["S1p"]` |
| `o11__S1.dat` | first seasonal factors of part B | `n + n_f` | `internals["S1"]` |
| `o12__A1.dat` | seasonally adjusted with `S1` | `n + n_f` | `internals["A1"]` |
| `o13_TC2.dat` | Henderson trend-cycle of part B | `n + n_f` | `internals["TC2"]` |
| `o14_SI2.dat` | SI ratios from `TC2` | `n + n_f` | `internals["SI2"]` |
| `o15_S2p.dat` | final seasonal, not normalized (from `SI3`) | `n + n_f` | `internals["S2p"]` |
| **`o16__S2.dat`** | **final seasonal** | `n + n_f` | **`seasonal`** |
| **`o17__A2.dat`** | **final seasonally adjusted** | `n + n_f` | **`adjusted`** |
| **`o18_TC3.dat`** | **final trend-cycle** | `n + n_f` | **`trend`** |
| **`o19__I3.dat`** | **final irregular** | `n + n_f` | **`irregular`** |
| `o20_SUM.dat` | summary table (one header line, then one row per period: index, cycle position, observed, TC3, S2, I3, A2, three effects). Values are printed with fixed decimals, so use `o16`–`o19` for exact values | `n + n_f` rows | — |
| `o21_INT.dat` | internal data: the parameters used, the Henderson terms (`ih_term` of part B, `fh_term` of the final trend, then those of parts C and D) and the seasonal MA term (`swm_term`) selected, and the lengths of all series. If O = 1, a last line gives `ic_method` | text | `diagnostics` |
| `o22_SI1w.dat` | extreme-value weights for `SI1` | `n + n_f` (padded) | `internals["w1"]` |
| `o23_SI1r.dat` | `SI1` after extreme-value replacement | `n + n_f` (padded) | `internals["SI1r"]` |
| `o24_SI2w.dat` | extreme-value weights for `SI2` | `n + n_f` | `internals["w2"]` |
| `o25_SI2r.dat` | `SI2` after extreme-value replacement | `n + n_f` | `internals["SI2r"]` |
| `o26_IBw.dat` | weights of the irregular in part B (table B17 of X-13ARIMA-SEATS) | `n + n_f` | `internals["wIb"]` |
| `o27__C1.dat` | input of part C: `o07` without the extreme values found in part B (C1) | `n + n_f` | `internals["C1"]` |
| `o28_ICw.dat` | weights of the irregular in part C (C17) | `n + n_f` | `internals["wIc"]` |
| `o29__D1.dat` | input of part D: `o07` without the extreme values found in part C (D1) | `n + n_f` | `internals["D1"]` |
| `o30_SI3.dat` | SI ratios from which the final seasonal factors are estimated | `n + n_f` | `internals["SI3"]` |

**Padding at the series edges.** Where a value cannot be computed, the file
still keeps the full length and the cell is filled with a fixed value:

- `o08_TC1`, `o09_SI1`, `o23_SI1r` (the centred moving average is not
  defined at the edges): `(G − 1) / 2` cells at each end for an odd period,
  `G / 2` cells at each end for an even period. Fill value: **0.0** for the
  multiplicative and log models, **−999.0** for the additive model.
- `o22_SI1w` (weights): the same edge cells are filled with **1.0**.
- The other series have no padding.

(`decompose()` exposes the same series in `internals` as plain lists with
the same fill convention; `internals` carries no backward-compatibility
guarantee.)

## 5. A minimal run

This creates a work directory with a synthetic 70-day series (period 7, no
forecast, no holiday/AO/LS adjustment, multiplicative model) and runs it.

```python
import math, pathlib

wd = pathlib.Path("demo"); (wd / "in_data").mkdir(parents=True, exist_ok=True)

values = [(100 + 0.5 * i) * (1 + 0.2 * math.sin(2 * math.pi * (i % 7) / 7))
          * (1 + 0.01 * math.sin(1.7 * i)) for i in range(70)]
(wd / "in_data" / "i01_org_ser.dat").write_text(
    "\n".join(repr(v) for v in values) + "\n")

params = [1, 0, 0, 0.0, 0, 0, 7, 3, 1, 1, 1.5, 2.5, 0]   # A ... M
lines = ["-" * 60, "Please set following parameters"]
for letter, v in zip("ABCDEFGHIJKLM", params):
    lines += ["-" * 60, f"{letter}. parameter", str(v)]
(wd / "in_data" / "i00_inp.dat").write_text("\n".join(lines) + "\n")
```

```bash
seasadj demo
```

The final series appear in `demo/out_data/` as `o16__S2.dat` (seasonal),
`o17__A2.dat` (seasonally adjusted), `o18_TC3.dat` (trend-cycle) and
`o19__I3.dat` (irregular), each with 70 lines. For the multiplicative model
the observed series is, up to rounding, the product of `o18`, `o16` and `o19`.
`o21_INT.dat` shows which filters were selected.

If the estimated trend is zero or negative somewhere (multiplicative and log
models), those values are replaced and the run goes on, see
[api.md](api.md#15-warnings). The program then prints lines that start with
`WARNING:` to standard output, with the trends concerned and the positions of
the values, counted from 1 (at most ten per trend). The exit status is still 0.
For example:

```
WARNING: The estimated trend was zero or negative at some points. These values were replaced using the nearest positive values, and the calculation continued.
WARNING:   Intermediate trend (D7): count = 1, position = 7
WARNING:   Final trend (D12): count = 1, position = 7
WARNING: Results around these points need caution. Check the data for outliers and level shifts, and the forecast if there is one.
```

On failure the program prints `ERROR: <reason>` and exits with status 1; for
example, a work directory without `in_data/i00_inp.dat` reports which file is
missing and the expected layout.
