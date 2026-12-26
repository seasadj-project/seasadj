# seasadj

X-11 style seasonal adjustment, generalized to an arbitrary cycle length.
`period=7` for the day-of-week cycle of daily data, `period=24` for the
daily cycle of hourly data, or any other cycle length your data has —
the X-11 core of X-13ARIMA-SEATS accepts only periods 12 and 4 (monthly and
quarterly data), and this package covers the rest.

[日本語版 README](https://github.com/seasadj-project/seasadj/blob/main/README.ja.md)

**Feedback wanted:** if you try `seasadj` on your own data, please tell us how it went — see [Tell us how it worked and what could be improved](#tell-us-how-it-worked-and-what-could-be-improved).

## Why this exists

X-13ARIMA-SEATS is the standard tool for seasonal adjustment, but its X-11
core is hard-wired for monthly (period 12) or quarterly (period 4) data.
More and more real series — daily data with a weekly cycle, hourly data
with a daily cycle, etc. — don't fit that mold.

This package takes the X-11 procedure apart: outlier, holiday and
level-shift adjustment and forecast extension are left to a RegARIMA
pre-adjustment such as X-13ARIMA-SEATS, which has a proven track record.
The cycle-length-bound X-11 core — moving averages, automatic seasonal
filter selection, extreme-value replacement — is reimplemented here with
the cycle length as a parameter. Some of X-11's decision rules keep their
monthly values; see [Algorithm](#algorithm).

## Related software

| Tool | Periods | Notes |
|---|---|---|
| X-13ARIMA-SEATS (and wrappers such as the R package `seasonal`) | X-11 core: 12 and 4 | The standard for monthly and quarterly data. `seasadj` relies on it for pre-adjustment |
| JDemetra+ 3.x modified X-11 (R package `rjd3highfreq`) | Any, including fractional ones such as 365.25; several seasonal patterns | A modified X-11 for infra-monthly data; needs R and Java. It lacks the classical data-driven selection of the trend-cycle and seasonal filters |
| STL / MSTL (for example in `statsmodels`) | Any; MSTL handles several at once | Loess-based smoothing, a different decomposition approach |
| R package `dsa` | Daily data | Seasonal and calendar adjustment of daily series (the DSA approach of Ollech) |
| `seasadj` | One integer period per run | The classical X-11 procedure with the period as a parameter; pure Python |

`seasadj` is for users who want the classical X-11 procedure — including
its automatic choice of the seasonal and trend filters — at a period other
than 12 or 4, in plain Python and without other dependencies. If your data
has a fractional period or several seasonal patterns at once, JDemetra+ 3.x
or MSTL is the better fit. Note that `seasadj` applies the filter selection
rules with their monthly thresholds for every period; see
[Algorithm](#algorithm).
At period 12 its results are close to, but not identical with, those of
X-13ARIMA-SEATS; [docs/api.md][api-differences] lists the differences.

References: Webel, K. and Smyk, A. (2024), "Seasonal Adjustment of
Infra-Monthly Time Series with JDemetra+", *Journal of Official Statistics*
40(4), 783–828; Webel, K. (2026), "Some thoughts on modified X-11 seasonal
adjustments for time series with complex seasonality", Deutsche Bundesbank
Discussion Paper 32/2026; Ollech, D. (2021), "Seasonal Adjustment of Daily
Time Series", *Journal of Time Series Econometrics* 13(2), 235–264;
Cleveland, R. B., Cleveland, W. S., McRae, J. E. and Terpenning, I. (1990),
"STL: A Seasonal-Trend Decomposition Procedure Based on Loess", *Journal of
Official Statistics* 6(1), 3–73; Bandara, K., Hyndman, R. J. and Bergmeir, C.
(2025), "MSTL: A Seasonal-Trend Decomposition Algorithm for Time Series with
Multiple Seasonal Patterns", *International Journal of Operational Research*
52(1), 79–98.

## Features

- Multiplicative, additive and log-additive decomposition modes
- Log-additive mode includes the Thomson & Ozaki (2002) trend bias
  correction
- Outlier handling via SI ratios (X-11 extreme value replacement)
- Automatic seasonal filter selection (3x3/3x5/3x9) via the moving seasonality
  ratio (MSR)
- Automatic Henderson moving average term selection (9, 13 or 23 terms)
- Zero dependencies (standard library only)

## Install

Requires Python 3.10 or later.

```bash
pip install seasadj
```

On a new Windows PC, `python` may be only a shortcut to the Microsoft Store.
If `python --version` does not print a version number such as `Python 3.12.x`,
install Python first from <https://www.python.org/downloads/>.

`pip install seasadj` installs the program only. The README, the tutorial and
the API reference are on GitHub: <https://github.com/seasadj-project/seasadj>.

## Quick start

Put your series in a CSV file (one value column, optionally with a header and
a date column) and run:

```bash
pip install seasadj
seasadj data.csv --period 7
```

This writes `data_seasadj.csv` next to the input, with the columns
`date,observed,prior_adjusted,trend,seasonal,irregular,adjusted` (the `date`
column is copied from your file, if it has one; it is only a label and is never
interpreted), and prints a short summary of the run. `--period` is the length
of the seasonal cycle (7 for the day-of-week cycle of daily data). Options:

| Option | Default | Description |
|---|---|---|
| `--period N` | required | Seasonal cycle length |
| `--column NAME\|INDEX` | last column | Column holding the observed values (header name or 0-based index) |
| `--date-column NAME\|INDEX` | first column | Label column, copied to the output heading only |
| `--no-header` | | The first row is data, not a header |
| `--first-position N` | `1` | Cycle position of the first value |
| `--model {multiplicative,additive,log}` | `multiplicative` | Decomposition model |
| `--seasonal-ma {3,5,9}` | `3` | Initial seasonal moving average term |
| `--sigma LOW UPPER` | `1.5 2.5` | Sigma limits for extreme-value replacement |
| `--no-replace-extreme` | | Turn off extreme-value replacement |
| `-o, --output PATH` | `<input>_seasadj.csv` | Output file (`-` for standard output) |
| `--quiet` | | No summary on standard error |

Forecast extension and holiday / outlier / level-shift adjustment are not
available in CSV mode; use the Python API or the file mode below for those.

The input may hold at most 7,300 values, forecast extension included. For
hourly data (`--period 24`), about 304 days (7,296 values) is the practical
limit; cut a longer series down before running.

Leave `--first-position` at its default of 1 unless you have a reason to
change it. The date column is only copied as a label; the position within the
cycle (for example the weekday) is never inferred from it, and
`--first-position` does not normally change the decomposition (see
`first_position` in the API reference below for the rare exception).

## Three ways to use it

| Interface | Use it when |
|---|---|
| **CSV mode** — `seasadj data.csv --period 7` | You have a CSV file and want the result as a CSV file. The easiest start |
| **Python API** — `decompose(data, period)` | You work in Python, or need forecast extension, holiday/outlier/level-shift adjustment or the diagnostics |
| **File mode** — `seasadj <workdir>` | You are migrating from the Fortran version, or need its intermediate output files |

New to `seasadj`? The [tutorial](https://github.com/seasadj-project/seasadj/blob/main/docs/tutorial.md) walks through one series
from start to finish. The complete reference for all three interfaces is
[docs/api.md][api].

## Python API

```python
import math
from seasadj import decompose

# a synthetic series with a 7-day seasonal cycle
data = [100 + 0.05 * i + 20 * math.sin(2 * math.pi * i / 7) for i in range(400)]

result = decompose(data, period=7)

print(result.trend[:5])      # trend-cycle component
print(result.seasonal[:5])   # seasonal component
print(result.adjusted[:5])   # seasonally adjusted series
print(result.irregular[:5])  # irregular component
```

`decompose()` returns a `Decomposition` with `trend`, `seasonal`, `adjusted`
and `irregular` series (all plain lists), plus the original `observed`
series and diagnostics. For multiplicative/log models,
`prior_adjusted ≈ trend * seasonal * irregular`; for the additive model,
`prior_adjusted ≈ trend + seasonal + irregular`.

The multiplicative and log models require strictly positive `data` (and
`forecast`, if given); `decompose()` raises `SeasadjError` otherwise. The
additive model accepts zero and negative values.

## Examples

[examples/](https://github.com/seasadj-project/seasadj/tree/main/examples) reproduces the day-of-week seasonal adjustment
analysis of Arita (2022) — see the Citation section below — on real daily
COVID-19 case counts, using only public data. For a step-by-step
explanation on a synthetic series instead, see the
[tutorial][tutorial].

## Tell us how it worked and what could be improved

`seasadj` was released only recently, and reports from people who have used
it help the most. We especially welcome:

- **Your own series with a cycle other than monthly or quarterly** — daily
  data with a weekly cycle, hourly data with a daily cycle, or other series
  that X-13ARIMA-SEATS cannot handle. Please let us know whether it ran and
  whether the decomposition looks sensible.
- **Comparisons with other tools** — X-13ARIMA-SEATS for monthly or quarterly
  data, STL/MSTL, JDemetra+, or whatever you use now. Differences are as
  useful as agreements for improving the package.
- **Installation and documentation** — please tell us whether `pip install`
  and the [Quick start](#quick-start) worked on your system, and whether
  anything was unclear.

**How to tell us:** open a GitHub issue and pick a template —
[bug report][issue-bug],
[comparison / usage report][issue-usage],
or [question][issue-question].
Issues are the only contact channel. English or Japanese are both fine.

You don't need to share your data; a description of the series with the key
numbers is enough. Please don't post confidential data. See
[CONTRIBUTING.md](https://github.com/seasadj-project/seasadj/blob/main/CONTRIBUTING.md)
for more, including how to propose code changes.

## Preparing inputs with X-13ARIMA-SEATS

`decompose()` expects data that has already been adjusted for holidays,
outliers and level shifts (or you can pass those effects directly — see the
API reference below) and, optionally, a forecast extension. The usual way to
get these is a RegARIMA run in X-13ARIMA-SEATS. X-13's `transform` spec
applies only to the RegARIMA estimation; the tables it saves are on the
original scale of the series, and its choice decides the form of the saved
regression effects:

- **Multiplicative or log model**: run X-13 with `transform{function=log}`.
  The saved regression effects are then ratios (values near 1.0); pass them as
  `holiday_effect` / `ao_effect` / `ls_effect`. Whether you then use
  `model="multiplicative"` or `model="log"` is your choice: both take the
  effects as factors.
- **Additive model**: run X-13 with no transformation (the default). The
  saved regression effects are then on the scale of the series (values near
  0.0, the "amount to subtract"); pass them as the same arguments with
  `model="additive"`.

In both cases, X-13's saved forecasts (`forecast{save=(forecasts)}`) are on
the original scale and can be passed as `forecast`. The
[tutorial](https://github.com/seasadj-project/seasadj/blob/main/docs/tutorial.md#7-prior-adjustment-with-x-13arima-seats) shows the
whole procedure.

Mixing the two — e.g. passing multiplicative-style effect factors while
`model="additive"` — will silently produce a wrong adjustment, since the
additive model treats the effect arguments as amounts to *subtract*, not
factors to divide by.

## File mode (Fortran-compatible CLI)

For compatibility with the original Fortran program, `seasadj` also has a
file-based mode that reads a working directory laid out as `in_data/`
(`para/` is optional: the weight files are bundled with the package) and
writes `out_data/`:

```bash
seasadj <workdir>
# or
python -m seasadj <workdir>
```

See [docs/file-formats.md](https://github.com/seasadj-project/seasadj/blob/main/docs/file-formats.md) for the file formats. (The
module-to-Fortran-source mapping is in
[docs/porting-notes.ja.md][porting-notes]; developer-facing,
Japanese.) For new work, the CSV mode or the Python API is recommended.

## API reference

Full reference: [docs/api.md](https://github.com/seasadj-project/seasadj/blob/main/docs/api.md)

### `decompose(data, period, **kwargs) -> Decomposition`

| Argument | Default | Description |
|---|---|---|
| `data` | required | Observed values (list/tuple/`np.ndarray`/`pd.Series` of numbers) |
| `period` | required | Seasonal cycle length (2 or larger), e.g. 7 for a day-of-week cycle |
| `first_position` | `1` | Declares the cycle position of `data[0]` (1..period). The X-11 filters work on positions relative to the start of the series, so this does not normally change the decomposition; it affects the position column of the file-mode summary and the complete-cycle trim point used when the seasonal filter length is chosen, and through the latter can occasionally change the result |
| `model` | `"multiplicative"` | `"multiplicative"`, `"additive"` or `"log"` |
| `forecast` | `None` | Forecast-extension values (e.g. from X-13ARIMA-SEATS) |
| `holiday_effect` | `None` | Holiday prior-adjustment factor per period |
| `holiday_regressor` | `None` | Holiday regression variable; required if `holiday_effect` and `forecast` are both given |
| `holiday_coef` | `0.0` | Holiday regression coefficient |
| `ao_effect` | `None` | Additive-outlier prior-adjustment factor |
| `ls_effect` | `None` | Level-shift prior-adjustment factor |
| `seasonal_ma` | `3` | Initial seasonal moving average term: 3, 5 or 9 (3x3/3x5/3x9) |
| `replace_extreme` | `True` | Outlier replacement (X-11 extreme value replacement) |
| `sigma` | `(1.5, 2.5)` | `(lower, upper)` sigma limits for outlier replacement |
| `ft_o` | `1` | Running position of the first observation (rarely changed) |
| `verbose` | `False` | If `True`, print progress lines; otherwise they land in `diagnostics["log"]` |

Data length: at least 20 observations and a minimum that depends on
`period` (56 for `period=7` with the defaults; see
[docs/api.md][api-data-length]), and **at most 7,300 values in
total, counting the forecast extension**.

Raises `SeasadjError` on invalid input. Validation reports the first
failure it finds, checking data length before checking that values are
positive (relevant for the multiplicative and log models). Missing values
(NaN), infinities and a series with no variation (for example a constant
series) are rejected as well.

### `Decomposition`

All series are plain 0-based lists. `n_total = n_observed + n_forecast`;
index `n_observed` onward is the forecast-extension period.

| Field | Length | Content |
|---|---|---|
| `observed` | n_observed | The input data |
| `prior_adjusted` | n_total | Data after holiday/outlier/level-shift adjustment (log model: back-transformed to the original scale) |
| `trend` | n_total | Trend-cycle component |
| `seasonal` | n_total | Seasonal component |
| `irregular` | n_total | Irregular component |
| `adjusted` | n_total | Seasonally adjusted series |
| `holiday_effect` / `ao_effect` / `ls_effect` | n_total | The effect series actually applied |
| `n_observed` / `n_forecast` | int | Observed / forecast-extension length |
| `period` | int | Echoes the `period` argument |
| `model` | str | Echoes the `model` argument |
| `diagnostics` | dict | `h_terms`, `sum_ratios`, `swm_term`, `msr_ratio`, `msr_count`, `si_replaced`, `bias_sig`, `log` |
| `internals` | dict | Intermediate series (`TC1`, `SI1`, `w1`, `SI1r`, `S1p`, `S1`, `A1`, `TC2`, `SI2`, `w2`, `SI2r`, `S2p`) and `ft_SI1`; series-edge padding (0.0 / -999.0 / weight 1.0) follows the same convention as the file-mode output |

## Algorithm

The X-11 procedure estimates trend-cycle, seasonal and irregular components
in three passes (initial trend → intermediate estimate → final estimate),
each refining the previous one's seasonal factor and Henderson-filtered
trend.

This package takes the period as a parameter in the initial centred moving
average, the SI ratios and seasonal moving averages (applied to values at the
same cycle position), the moving seasonality ratio and the extreme-value
replacement. Some decision rules, however, keep the values of monthly X-11
for every period: the Henderson trend filter is chosen from 9, 13 or 23 terms
with the thresholds 1.0 and 3.5, the seasonal moving average is chosen with
the MSR thresholds 2.5, 3.5, 5.5 and 6.5, and the filter weights are read
from fixed tables. This is a design choice of v1.x; period-dependent rules
may be considered in a future version, outside v1.x because they would
change numerical results. Details:
[docs/api.md][api-generalized].

References: Dagum, E. B. (1988), *The X-11-ARIMA/88 Seasonal Adjustment
Method*; the [JDemetra+ X-11 theory
documentation][jdemetra-x11];
Thomson, P. and Ozaki, T. (2002), trend bias correction for log-additive
decomposition.

## Development / testing

This package is a port of an original Fortran90 implementation (Ver16_00),
verified against 7 frozen golden-test cases (not distributed with this
package — see [docs/porting-notes.ja.md][porting-notes]) to match
bit-for-bit on Windows.

So that anyone can check the agreement with the Fortran program, the
repository and the source distribution include
[six public golden cases][golden-public]:
synthetic series together with the output of the Fortran program for them
(the Fortran source itself is not published). On Windows, where that output
was produced, the results are bit-identical and the tests require it. On other
platforms the last few bits may differ, because `exp`, `log` and `pow` come
from the operating system's math library (seen on Linux in the two log-model
cases); the tests require every value to agree within 1e-10 and the discrete
choices to agree exactly.

```bash
python -m pytest tests/test_golden_public.py -v   # pass / fail
python tests/test_golden_public.py                # bit-identity report per case
```

The other tests run on artificial, deterministic data. They check the
decomposition identity for all three models, that the Python API and the file
mode give identical results, even and odd periods, the minimum and maximum
data lengths together with the order of input validation, and the CSV mode of
the command line. `tests/test_golden.py` runs only where the private golden
data is present and is skipped otherwise.

```bash
pip install -e . pytest
python -m pytest tests/ -v
```

## Citation

If you use this package in research, please cite:

> Arita, Tetsuma (2022). "Assessment of the spread of COVID-19 in seven
> countries using a seasonal adjustment method." *Statistical Journal of
> the IAOS*, 38(2), 363-383. https://doi.org/10.3233/SJI-220932

## License / Commercial use

`seasadj` is licensed under the GNU Affero General Public License v3.0 or
later (AGPL-3.0-or-later) — see [LICENSE][license].

If the AGPL's terms don't work for your use case (e.g. embedding in
proprietary software), or if you are interested in research collaboration
or customization, inquiries are welcome — please open an issue on GitHub
to get in touch.

<!-- Reference-style links keep trailing punctuation out of the URL
     when tools read this README as plain text. -->
[api]: https://github.com/seasadj-project/seasadj/blob/main/docs/api.md
[tutorial]: https://github.com/seasadj-project/seasadj/blob/main/docs/tutorial.md
[issue-bug]: https://github.com/seasadj-project/seasadj/issues/new?template=bug_report.yml
[issue-usage]: https://github.com/seasadj-project/seasadj/issues/new?template=usage_report.yml
[issue-question]: https://github.com/seasadj-project/seasadj/issues/new?template=question.yml
[porting-notes]: https://github.com/seasadj-project/seasadj/blob/main/docs/porting-notes.ja.md
[api-data-length]: https://github.com/seasadj-project/seasadj/blob/main/docs/api.md#13-data-length
[api-generalized]: https://github.com/seasadj-project/seasadj/blob/main/docs/api.md#6-what-is-generalized-to-any-period-and-what-is-not
[api-differences]: https://github.com/seasadj-project/seasadj/blob/main/docs/api.md#differences-from-x-11-as-implemented-in-x-13arima-seats
[jdemetra-x11]: https://jdemetradocumentation.github.io/JDemetra-documentation/pages/theory/SA_X11.html
[golden-public]: https://github.com/seasadj-project/seasadj/blob/main/tests/golden_public/README.md
[license]: https://github.com/seasadj-project/seasadj/blob/main/LICENSE
