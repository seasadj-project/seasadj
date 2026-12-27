# API reference

This is the complete reference for `seasadj` 2.x. The README has a short
summary; where the two differ, this page is the authoritative one. For the
changes from 1.x, see [changes-in-2.0.md](changes-in-2.0.md).

- [1. `decompose()`](#1-decompose)
- [2. `Decomposition`](#2-decomposition)
- [3. `diagnostics`](#3-diagnostics)
- [4. `run()`](#4-run)
- [5. Command line](#5-command-line)
- [6. What is generalized to any period, and what is not](#6-what-is-generalized-to-any-period-and-what-is-not)
- [7. Compatibility](#7-compatibility)

For a worked example from a raw series to an adjusted one, see the
[tutorial](tutorial.md). The file formats of the working-directory mode are
in [file-formats.md](file-formats.md).

## 1. `decompose()`

```python
from seasadj import decompose

result = decompose(data, period, *, first_position=1, model="multiplicative",
                   forecast=None, holiday_effect=None, holiday_regressor=None,
                   holiday_coef=0.0, ao_effect=None, ls_effect=None,
                   seasonal_ma=3, trend_ma=None, ic_ratio_method="absolute",
                   replace_extreme=True,
                   sigma=(1.5, 2.5), ft_o=1, verbose=False)
```

Decomposes `data` into trend-cycle, seasonal and irregular components and
returns a [`Decomposition`](#2-decomposition). Everything after `period` is
keyword-only.

### 1.1 Arguments

| Argument | Type | Default | Allowed values | Meaning |
|---|---|---|---|---|
| `data` | sequence of numbers | required | see [1.3](#13-data-length) | Observed values. Any sequence whose items convert with `float()` (list, tuple, `np.ndarray`, `pd.Series`) |
| `period` | `int` | required | 2 or larger | Length of the seasonal cycle: 7 for the day-of-week cycle of daily data, 24 for the daily cycle of hourly data. It is never inferred from the data |
| `first_position` | `int` | `1` | `1`..`period` | The cycle position of `data[0]`, for example 4 for monthly data that start in April. **Set it when the data do not start at position 1: a wrong value can change the result.** The five-cycle windows of the [extreme-value treatment](#si_replaced) are cut at position 1, and only complete cycles, counted from position 1, are used to choose the seasonal filter ([`swm_term`](#swm_term)). It also sets the position column of the file-mode summary output |
| `model` | `str` | `"multiplicative"` | `"multiplicative"`, `"additive"`, `"log"` | Decomposition model. Numeric codes 0/1/2 are not accepted |
| `forecast` | sequence of numbers or `None` | `None` | at least 1 value | Forecast extension appended after `data` (for example, forecasts from a RegARIMA model). The decomposition runs on `data` and the extension together, so the filters near the end of the observed period use the extension values; the components are returned for the extension as well |
| `holiday_effect` | sequence or `None` | `None` | see [1.2](#12-effect-arguments) | Holiday prior-adjustment effect for each observation |
| `holiday_regressor` | sequence or `None` | `None` | see [1.2](#12-effect-arguments) | Holiday regression variable. Used only to extend `holiday_effect` over the forecast extension |
| `holiday_coef` | `float` | `0.0` | any | Holiday regression coefficient. Used only together with `holiday_regressor` |
| `ao_effect` | sequence or `None` | `None` | see [1.2](#12-effect-arguments) | Additive-outlier prior-adjustment effect |
| `ls_effect` | sequence or `None` | `None` | see [1.2](#12-effect-arguments) | Level-shift prior-adjustment effect |
| `seasonal_ma` | `int` | `3` | `3`, `5`, `9` | Seasonal moving average (3x3, 3x5 or 3x9) of the first seasonal factors in each of the parts B, C and D (see [3](#3-diagnostics)). The final seasonal moving average is chosen automatically ([`swm_term`](#swm_term)) |
| `trend_ma` | `None`, `str` or `int` | `None` | `None`, `"9-13-23"`, `"5-7"`, `5`, `7`, `9`, `13`, `23` | Number of terms of the Henderson trend filters. `None`: the rule `"5-7"` when `period` is 4, the rule `"9-13-23"` otherwise. `"9-13-23"` or `"5-7"`: that rule, whatever the period. A number: that length for all four trends. See [`h_terms`](#h_terms) |
| `ic_ratio_method` | `str` | `"absolute"` | `"absolute"`, `"x13"` | Formula of the I/C ratio that chooses the trend filters. The default is recommended; `"x13"` is the formula of X-13ARIMA-SEATS, for comparing with it. It matters only for the multiplicative model. See [Formula of the I/C ratio](#formula-of-the-ic-ratio) |
| `replace_extreme` | `bool` | `True` | | X-11 treatment of extreme values, both of the SI ratios ([`si_replaced`](#si_replaced)) and of the irregular ([`irregular_extremes`](#irregular_extremes)) |
| `sigma` | pair of numbers | `(1.5, 2.5)` | `0 < lower < upper` | `(lower, upper)` sigma limits of the extreme-value treatment. Values within `lower` standard deviations keep full weight, those beyond `upper` get weight 0, and the weight falls linearly in between. That it is a pair of finite numbers is always checked; the range `0 < lower < upper` only when `replace_extreme=True` |
| `ft_o` | `int` | `1` | `1` | Kept for the file mode (parameter I). Any value other than 1 is an error: for data that start in the middle of a cycle use `first_position`, and to leave out the first values remove them from `data` |
| `verbose` | `bool` | `False` | | `True` prints the progress lines of the file mode; `False` captures them in `diagnostics["log"]` |

### 1.2 Effect arguments

The effect arguments describe a prior adjustment that has already been
estimated elsewhere. Before the decomposition, the data (and the forecast
extension) are adjusted point by point:

| Model | Adjustment |
|---|---|
| `"multiplicative"` | `data / (holiday × ao × ls)` |
| `"log"` | `log(data / (holiday × ao × ls))`, then the additive pipeline on the logs |
| `"additive"` | `data − (holiday + ao + ls)` |

So for the multiplicative and log models the effects are **factors** (near
1.0), and for the additive model they are **amounts to subtract** (near 0.0).
Passing factors with `model="additive"` gives a wrong adjustment without any
error. An effect argument left at `None` is neutral (1.0, or 0.0 for the
additive model) over the whole series.

Lengths (`n_observed = len(data)`, `n_forecast = len(forecast)` or 0,
`n_total = n_observed + n_forecast`):

| Argument | Needed length | What is used |
|---|---|---|
| `holiday_effect` | at least `n_observed` | The first `n_observed` values. Over the forecast extension the holiday effect is computed from `holiday_regressor` (below); without a forecast extension, values beyond `n_observed` are ignored |
| `holiday_regressor` | at least `n_total` | **Required when `holiday_effect` and `forecast` are both given**, ignored otherwise. Only the values at index `n_observed` onward are used: the holiday effect there is `exp(holiday_coef × regressor)` for the multiplicative and log models, and `holiday_coef × regressor` for the additive model |
| `ao_effect`, `ls_effect` | at least `n_observed` | The first `n_observed` values. Over the forecast extension they are set to neutral (1.0, or 0.0 for the additive model) |

The effect series actually applied, including the forecast extension, are
returned in `Decomposition.holiday_effect` / `ao_effect` / `ls_effect`.

### 1.3 Data length

**Minimum.** All four of the following must hold. Note that the first
counts the observed values only, while the others count the observed
values plus the forecast extension.

1. `n_observed >= 20`
2. `n_total >= period × (seasonal_ma + 3)`
3. if `replace_extreme=True`: `n_total >= period × 8` (the second
   replacement of part B always uses a 3x5 moving average:
   `period × (5 + 3)`)
4. `n_total >= 23` (the longest Henderson filter). This one matters only for
   very short periods: 2, and 3 with `replace_extreme=False`

The minimum length is therefore the largest of these. For example:

| `period` | `seasonal_ma=3` (default) | `seasonal_ma=3`, `replace_extreme=False` | `seasonal_ma=5` | `seasonal_ma=9` |
|---|---|---|---|---|
| 7 | 56 | 42 | 56 | 84 |
| 12 | 96 | 72 | 96 | 144 |
| 24 | 192 | 144 | 192 | 288 |

(With `seasonal_ma=5` or `9`, `replace_extreme` does not change the minimum.)

**Maximum.** `n_total` — the observed values plus the forecast extension —
can be at most **7,300**. For hourly data with `period=24` this is about 10
months; for daily data, about 20 years. Longer input raises `SeasadjError`,
including the case where `data` and `forecast` are each within the limit but
their sum exceeds it.

### 1.4 Errors

`decompose()` raises `seasadj.SeasadjError` for invalid input. Validation
stops at the **first** failure, in this order:

1. the arguments themselves (`period`, `first_position`, `model`,
   `seasonal_ma`, `trend_ma`, `ic_ratio_method`, `ft_o`, `holiday_coef`, `sigma`, and
   `holiday_regressor` when it is required). A wrong type and a wrong value are reported
   separately: `period=7.0` gives `period must be an integer (got float)`,
   `period=1` gives `period must be 2 or larger (got 1)`. Integer types such
   as `numpy.int64` are accepted for `period`, `first_position`, `seasonal_ma`,
   `trend_ma` and `ft_o`; floats and `bool` are not. `sigma` must be a pair
   `(lower, upper)`;
2. each series argument, as it is read (`data`, then `forecast`,
   `holiday_effect`, `holiday_regressor`, `ao_effect`, `ls_effect`): the
   maximum length (`data` or `forecast` longer than 7,300, then `n_total`
   over 7,300, then each effect argument longer than 7,300 or
   (`holiday_regressor`, when it is used) shorter than `n_total`), and
   **missing values (NaN) or infinities**, which are rejected with the index
   (0-based) of the first offending value;
3. data length: `data` empty, `forecast` given but empty, then the four
   minimum-length rules of [1.3](#13-data-length);
4. for the multiplicative and log models: every value of `data` and
   `forecast` must be positive;
5. each effect argument shorter than `n_observed`;
6. for the multiplicative and log models: every effect value, including the
   computed forecast-extension values, must be positive (they are divisors).

So data length is checked before the values are checked for being positive:
data that is both too short and non-positive reports the length error.

During the computation two more conditions are checked. A series with **no
variation at all** (for example a constant series, or an additive series of
zeros) is rejected with `SeasadjError`, because the trend filter is chosen
from the ratio of the irregular's to the trend's change from one point to the
next, and that ratio does not exist when the trend never changes. (This holds
for a fixed `trend_ma` too.) Seasonal adjustment needs a series that varies;
a series that varies even slightly is not affected.

The other condition concerns the multiplicative and log models: if the
estimated trend has **no positive value** that could replace the zero or
negative ones (see [1.5](#15-warnings)), `SeasadjError` is raised.

`decompose()` writes nothing to standard output when it raises, whatever
`verbose` is (with `verbose=True` the progress lines printed before the
failure remain).

Missing values are never filled in for you. Fill gaps (for example by
interpolation) or remove them before calling `decompose()`. The CSV mode of
the command line rejects empty and non-numeric cells with the row number and
the column name.

### 1.5 Warnings

A Henderson filter has some negative weights, so the trend it estimates can be
zero or negative even when every value of the series is positive. This happens
around very large jumps, and a multiplicative decomposition with such a trend
makes no sense: the seasonally adjusted values can become negative too.

Since version 2.1.0, `decompose()` replaces these values, as X-13ARIMA-SEATS
does, and goes on. Each one becomes the mean of the nearest positive trend
values before and after it, or the only one there is. The value after it is
looked for in the observed period only.

| Model | Trends that are corrected |
|---|---|
| `"multiplicative"` | the Henderson trends of parts B, C and D, and the final trend |
| `"log"` | the final trend, after the trend bias correction |
| `"additive"` | none: a negative trend is valid there |

Whenever a value has been replaced, `decompose()` issues a
`seasadj.SeasadjWarning` (a `UserWarning`) that tells where, and lists the
values in [`trend_fixed`](#trend_fixed). Without the warning, nothing was
replaced. Take it as a sign to look at the data around these points: outliers,
level shifts and poor forecasts are the common causes, and a prior adjustment
(`ao_effect`, `ls_effect`) is usually better than relying on the replacement.

```python
import warnings
from seasadj import SeasadjWarning, decompose

data = [3, 5, 1, 20, 2, 1, 1, 1, 5, 20, 2, 10, 1, 2, 1, 2,
        10, 3, 1, 10, 1, 1, 1, 20, 1, 1, 1, 1, 2, 2, 1, 1]

with warnings.catch_warnings():
    warnings.simplefilter("ignore", SeasadjWarning)   # or "error" to stop
    result = decompose(data, period=4)
print(result.diagnostics["trend_fixed"])
```

```
[('D7', [6]), ('D12', [6])]
```

## 2. `Decomposition`

All series are plain Python lists of floats, indexed from 0. Index
`n_observed` onward is the forecast extension.

| Field | Length | Content |
|---|---|---|
| `observed` | `n_observed` | The input `data` |
| `prior_adjusted` | `n_total` | Data (and forecast extension) after the prior adjustment of [1.2](#12-effect-arguments). For the log model, back-transformed to the original scale |
| `trend` | `n_total` | Trend-cycle component. For the log model, includes the trend bias correction of Thomson & Ozaki (2002) (see [`bias_sig`](#bias_sig)) |
| `seasonal` | `n_total` | Seasonal component (factors near 1 for the multiplicative and log models, deviations near 0 for the additive model) |
| `irregular` | `n_total` | Irregular component. For the log model, `adjusted / trend` |
| `adjusted` | `n_total` | Seasonally adjusted series: `prior_adjusted / seasonal` (`− seasonal` for the additive model) |
| `holiday_effect`, `ao_effect`, `ls_effect` | `n_total` | The effect series actually applied |
| `n_observed`, `n_forecast` | `int` | Lengths of `data` and of the forecast extension |
| `period` | `int` | The `period` argument |
| `model` | `str` | The `model` argument |
| `diagnostics` | `dict` | The automatic choices made during the run — see [3](#3-diagnostics) |
| `internals` | `dict` | Intermediate series: `TC1`, `SI1`, `w1`, `SI1r`, `S1p`, `S1`, `A1`, `TC2`, `SI2`, `w2`, `SI2r` and `wIb` of part B, the input `C1` and the weights `wIc` of part C, the input `D1` and the SI ratios `SI3` of part D, the unnormalized final seasonal factors `S2p`, and `ft_SI1`. [file-formats.md](file-formats.md#4-o01--o30--output-series) describes each of them. Entries at the series edges that have no value are padded with 0.0 (multiplicative and log), -999.0 (additive) or 1.0 (weights), as in the file-mode output. **Not covered by the compatibility guarantee**: keys and contents may change in any release |

Within floating-point rounding:

- multiplicative and log models: `prior_adjusted ≈ trend × seasonal × irregular`
- additive model: `prior_adjusted ≈ trend + seasonal + irregular`

## 3. `diagnostics`

`diagnostics` records which filters were chosen, and why. The names of the
parts below are those of X-11:

- **Part B** starts from the prior-adjusted series. A centred `period`-term
  moving average gives a first trend, the `seasonal_ma` filter gives first
  seasonal factors, and a Henderson filter gives a better trend from the
  series adjusted with them. Extreme SI ratios are replaced on the way. A 3x5
  seasonal filter then gives new seasonal factors, and with them the
  irregular. Its extreme values are taken out of the prior-adjusted series,
  which gives the input of part C.
- **Part C** repeats this from its own input, without replacing SI ratios. The
  extreme values of the irregular found here are taken out of the
  prior-adjusted series, which gives the input of part D.
- **Part D** repeats the first steps, up to the Henderson trend, and then
  chooses the final seasonal filter and estimates the final seasonal factors.
- **Final estimates**: `adjusted` is the prior-adjusted series, extreme
  values included, without the final seasonal factors. `trend` is a Henderson
  moving average of the input of part D without the final seasonal factors.

With `replace_extreme=False` nothing is taken out, so parts C and D start from
the prior-adjusted series as well.

Example (the series of the README):

```python
import math
from seasadj import decompose

data = [100 + 0.05 * i + 20 * math.sin(2 * math.pi * i / 7) for i in range(400)]
d = decompose(data, period=7).diagnostics
for key in ("h_terms", "sum_ratios", "h_terms_all", "sum_ratios_all",
            "swm_term", "msr_ratio", "msr_count", "si_replaced",
            "irregular_extremes", "bias_sig", "trend_fixed"):
    print(key, d[key])
```

```
h_terms [9, 9]
sum_ratios [0.1314068009974327, 0.14391895740589822]
h_terms_all [9, 9, 9, 9]
sum_ratios_all [0.1314068009974327, 0.08793686489077111, 0.08761814136156046, 0.14391895740589822]
swm_term 3
msr_ratio 0.04125079937154866
msr_count 0
si_replaced [(12, 394), (10, 400)]
irregular_extremes [(14, 400), (14, 400)]
bias_sig 0.0
trend_fixed []
```

### `h_terms`

`[initial, final]`: the number of terms of the Henderson moving average used
for the trend of part B (initial) and for the final trend. The possible values
are 5, 7, 9, 13 and 23. [`h_terms_all`](#h_terms_all-sum_ratios_all) has the
trends of parts C and D as well.

Rule (applied separately to each of the four trends, to the seasonally
adjusted series at that point):

1. Smooth the series with a Henderson moving average of 13 terms (rule
   `"9-13-23"`) or 5 terms (rule `"5-7"`) as a preliminary trend, and divide
   the series by it (subtract, for the additive and log models) to get a
   preliminary irregular.
2. Over the observed period, leaving out the first and last 6 points (rule
   `"9-13-23"`) or 2 points (rule `"5-7"`), add up the absolute changes from
   one point to the next — percent changes for the multiplicative model,
   differences for the additive and log models — of the preliminary irregular
   and of the preliminary trend. The forecast extension is not included in
   the sums. [Formula of the I/C ratio](#formula-of-the-ic-ratio) has the
   details for the multiplicative model.
3. The ratio irregular / trend of these two sums (the I/C ratio, reported in
   [`sum_ratios`](#sum_ratios)) selects the filter. Rule `"5-7"` first
   multiplies it by 3, to put quarterly changes on the scale of monthly ones:

| Rule | I/C ratio | Henderson terms |
|---|---|---|
| `"9-13-23"` | below 1.0 | 9 |
| | 1.0 to 3.5 (inclusive) | 13 |
| | above 3.5 | 23, but 13 in part B |
| `"5-7"` | below 3.5 | 5 |
| | 3.5 or above | 7, but 5 in part B |

With the default `trend_ma=None`, period 4 uses the rule `"5-7"` and every
other period the rule `"9-13-23"`. The thresholds are the same for every
`period` (see [6](#6-what-is-generalized-to-any-period-and-what-is-not)).

With a fixed `trend_ma` (5, 7, 9, 13 or 23), all four trends use that number
of terms. The ratios are still calculated, by the rule `trend_ma=None` would
use, but only for the diagnostics.

### Formula of the I/C ratio

`ic_ratio_method` sets how step 2 above measures the change from `x[t-1]` to
`x[t]` in the multiplicative model. It does nothing in the additive and log
models, and with a fixed `trend_ma` it affects only the diagnostics.

| `ic_ratio_method` | Change |
|---|---|
| `"absolute"` (default) | `abs(x[t] / x[t-1] - 1)` |
| `"x13"` | `abs(x[t] - x[t-1]) / x[t-1]`, as in X-13ARIMA-SEATS |

As long as `x[t-1]` is positive, the two are the same apart from rounding. They
differ only where the preliminary trend of step 1 is negative, which can happen
around very large jumps (this trend serves only to choose the filter, and is
not corrected as in [1.5](#15-warnings)). The changes of `"x13"` are negative
there and cancel others in the sum, so the ratio can become negative or very
large. For the series of [1.5](#15-warnings):

| `ic_ratio_method` | `sum_ratios_all` | `h_terms_all` |
|---|---|---|
| `"absolute"` | 5.31, 5.01, 2.01, 2.40 | 5, 7, 5, 5 |
| `"x13"` | 5.31, 5.01, -2.76, 130.62 | 5, 7, 5, 7 |

We recommend the default, in which no change is negative and none cancels
another. It has limits too: where the preliminary trend is close to zero, the
changes become very large with either formula. Use `"x13"` to compare results
with those of X-13ARIMA-SEATS, or to reproduce them.

If the changes of the preliminary trend add up to exactly zero, as in a constant
series, the ratio does not exist. X-13ARIMA-SEATS then sets it to 999;
`seasadj` stops with an error (see [1.4](#14-errors)), with either formula.

### `sum_ratios`

`[initial, final]`: the ratios of step 3 above for the same two trends (with
the rule `"5-7"`, after the multiplication by 3). A large ratio means a noisy
series relative to its trend, and so a longer (smoother) Henderson filter.

### `h_terms_all`, `sum_ratios_all`

The same for all four trends: `[part B, part C, part D, final]`. The first and
the last entry are those of `h_terms` and `sum_ratios`.

### `swm_term`

The seasonal moving average chosen for the final seasonal factors: `3`
(3x3), `5` (3x5) or `9` (3x9). It is chosen in part D by the moving
seasonality ratio (MSR):

1. For each cycle position, smooth the SI ratios with a 7-term simple moving
   average (at the ends, the missing values are replaced by the mean of the
   first or last three ratios) to get preliminary seasonal factors, and
   divide the SI ratios by them (subtract, for the additive and log models)
   to get a preliminary irregular.
2. For each cycle position, add up the absolute changes from one cycle to the
   next of the preliminary irregular and of the preliminary seasonal factors
   (percent changes for the multiplicative model, differences for the
   additive and log models). Multiply the two sums by constants that depend
   on the number of changes, and add them up over the positions. The MSR is
   the irregular total divided by the seasonal total.
3. Only the observed period is used, up to the end of its last complete
   cycle (cycle boundaries follow `first_position`).
4. The MSR selects the filter:

| MSR | Seasonal moving average |
|---|---|
| 2.5 or below | 3x3 |
| above 2.5 and below 3.5 | undecided: retry |
| 3.5 to 5.5 (inclusive) | 3x5 |
| above 5.5 and below 6.5 | undecided: retry |
| 6.5 or above | 3x9 |

When the MSR falls in an undecided range, it is computed again with one more
cycle left out at the end of the series, until a filter is chosen. If fewer
than five cycles are left, 3x5 is used.

The thresholds 2.5, 3.5, 5.5 and 6.5 are the same for every `period`.

### `msr_ratio`

The MSR of the last attempt: the one that decided `swm_term`, or the last one
possible if none did. It is `999.99` if the preliminary seasonal factors did
not change, or hardly (a ratio above 999); 3x9 is chosen then. It is `nan` if
the observations up to the end of the last complete cycle cover less than
five cycles, so that no MSR was computed; `swm_term` is 5 then.

### `msr_count`

The number of undecided attempts. `0` means the first attempt decided. If no
attempt decided, 3x5 was used by default and `msr_ratio` is in an undecided
range.

### `si_replaced`

The replacement of extreme SI ratios in part B, as a list of two
`(replaced, checked)` pairs: one for the SI ratios of the first trend and one
for those of the Henderson trend. `checked` is the number of SI ratios
examined, and `replaced` the number that got a weight below 1.

1. Preliminary seasonal factors, from the `seasonal_ma` filter for the first
   pair and a 3x5 filter for the second, give a preliminary irregular.
2. Each value gets a weight from its deviation, measured in standard
   deviations, and the limits of `sigma`. The standard deviation is taken
   over five cycles centred on the cycle of the value (the first and the last
   five for the cycles at the ends), and computed a second time without the
   values that got weight 0. Cycles start at position 1 (see
   `first_position`), and an incomplete cycle at either end is added to the
   nearest five complete ones. With fewer than five complete cycles, there is
   one window, the whole series.
3. A ratio with a weight below 1 is replaced by the average of itself, with
   its weight, and the four nearest full-weight ratios at the same cycle
   position (two on each side where possible). If there are fewer than four,
   the simple average of all the ratios at that position is used.

In the first pair, `checked` is smaller than `n_total` because the centred
moving average of the first trend leaves no SI ratio at the series edges.

With `replace_extreme=False`, `si_replaced` is an empty list `[]`.

### `irregular_extremes`

The extreme values of the irregular, as a list of two `(extreme, checked)`
pairs: one for part B and one for part C. `extreme` is the number of values
with a weight below 1, by the same rule as step 2 above. Their extreme part is
taken out of the series that the next part starts from. `checked` is
`n_total`. The weights themselves are in `internals` (`wIb`, `wIc`).

With `replace_extreme=False`, `irregular_extremes` is an empty list `[]`.

### `bias_sig`

The trend bias correction factor of the log model,
`exp(sum(I²) / (2n))`, where `I` is the irregular of part C in the log domain
over all `n = n_total` values, the forecast extension included (Thomson &
Ozaki, 2002). The back-transformed trend is multiplied by this factor and by
the seasonal factors smoothed with a `(2 × period − 1)`-term Henderson filter.
For the multiplicative and additive models, `bias_sig` is `0.0`.

### `trend_fixed`

The trend values that were zero or negative and have been replaced (see
[1.5](#15-warnings)), as a list of `(table, indices)` pairs. `table` is the name
of the trend in X-11: `"B7"`, `"C7"` and `"D7"` for the Henderson trends of
parts B, C and D, and `"D12"` for the final trend. `indices` lists all the
positions, counted from 0 as in `trend`; those from `n_observed` onward are in
the forecast extension. Tables without such values are left out, so the list is
empty when nothing was replaced.

### `log`

When `verbose=False`, the progress lines that the file mode prints (one line
per automatic choice). **The wording is not covered by the compatibility
guarantee**; read the other keys instead of parsing this text.

## 4. `run()`

```python
from seasadj import run

run(workdir=".")
```

Runs the working-directory (file) mode, the same as the original Fortran
program: reads the parameters and series from `workdir/in_data/`, writes 25
result files to `workdir/out_data/` and prints the progress lines. The weight
tables are always the ones bundled with the package; a `para/` folder in
`workdir` is ignored. For invalid input it prints one line `ERROR: ...`
to standard output and raises `SeasadjError` (only file mode does this:
`decompose()` and CSV mode do not print `ERROR:`). It returns a dict of internal values used by
the test suite; its contents are not covered by the compatibility guarantee.
See [file-formats.md](file-formats.md) for the files.

## 5. Command line

```
seasadj [PATH] [options]
python -m seasadj [PATH] [options]
```

If `PATH` is a file, it is read as CSV (CSV mode). If it is a directory —
or omitted, meaning the current directory — it is a working directory for
the file mode.

### 5.1 CSV mode

```
seasadj data.csv --period 7
```

Reads one column of values, runs `decompose()` and writes a CSV file with the
columns `date,observed,prior_adjusted,trend,seasonal,irregular,adjusted`
(`date` only if the input has a label column), one row per input row. Values
are written with full precision (Python `repr`).

| Option | Default | Meaning |
|---|---|---|
| `--period N` | required | Seasonal cycle length |
| `--column NAME\|INDEX` | last column | Column holding the values: header name or 0-based index |
| `--date-column NAME\|INDEX` | first column, unless it is the value column | Label column. Copied to the output as-is; never interpreted (in particular, `first_position` is not derived from it) |
| `--no-header` | | The first row is data. Without this option, the first row is taken as a header if its value cell is not a number |
| `--first-position N` | `1` | `first_position` |
| `--model {multiplicative,additive,log}` | `multiplicative` | `model` |
| `--seasonal-ma {3,5,9}` | `3` | `seasonal_ma` |
| `--trend-ma {9-13-23,5-7,5,7,9,13,23}` | the rule for the period | `trend_ma` |
| `--ic-ratio-method {absolute,x13}` | `absolute` | `ic_ratio_method` |
| `--sigma LOW UPPER` | `1.5 2.5` | `sigma` |
| `--no-replace-extreme` | | `replace_extreme=False` |
| `-o, --output PATH` | `<input stem>_seasadj.csv` next to the input | Output file; `-` for standard output. The input file is never overwritten |
| `--quiet` | | No summary on standard error |
| `--version` | | Print the version and exit |

A short summary (input, period, model, the chosen seasonal moving average
and Henderson terms, output) is printed to standard error. The input is read
as UTF-8 (a byte-order mark is accepted). Forecast extension and the effect
arguments are not available in CSV mode; use `decompose()` or the file mode.

If trend values were replaced (see [1.5](#15-warnings)), lines that start with
`seasadj: warning:` on standard error tell which ones, with `--quiet` as well.
Positions are counted from 1 there, and at most ten are shown per trend. The
exit status is still 0.

### 5.2 File mode

```
seasadj path/to/workdir
```

Same as [`run()`](#4-run). The CSV-mode options are rejected with a directory
`PATH`.

### 5.3 Exit status

| Status | Meaning |
|---|---|
| 0 | Success |
| 1 | Invalid input or a file that cannot be read or written. CSV mode prints one line `seasadj: error: ...` to standard error (nothing to standard output); only file mode prints `ERROR: ...`, to standard output, as the Fortran program does |
| 2 | Invalid command-line options (reported by `argparse`) |

## 6. What is generalized to any period, and what is not

`seasadj` follows the X-11 procedure. Some of its steps take the cycle
length as a parameter; others use the decision rules of monthly X-11 as they
are, for every period except 4, where the trend filter follows the quarterly
rule. X-11 defines rules only for monthly and quarterly series, so for other
periods the monthly ones are a choice of this package, not a standard.

**Steps that take `period` as a parameter:**

- the centred moving average of the initial trend (`period` terms for an odd
  period; a centred 2 × `period` average for an even period);
- the SI ratios, the seasonal factors and the seasonal moving averages
  (3x3, 3x5, 3x9 applied to the values at the same cycle position);
- the moving seasonality ratio (computed per cycle position, over complete
  cycles only);
- the extreme-value treatment (standard deviations over five cycles,
  replacement from ratios at the same cycle position);
- the smoothing of the seasonal factors in the log-model trend bias
  correction (a `(2 × period − 1)`-term Henderson filter).

**Rules that do not depend on `period`:**

- **Henderson trend filter**: chosen from 9, 13 or 23 terms with the
  thresholds 1.0 and 3.5 ([`h_terms`](#h_terms)), the values of monthly X-11.
  Period 4 is the exception: 5 or 7 terms, the rule of quarterly X-11. It is
  there to agree with X-13ARIMA-SEATS, not because it is more accurate.
  `trend_ma` selects either rule, or a fixed length, at any period.
- **Seasonal moving average selection**: MSR thresholds 2.5, 3.5, 5.5 and
  6.5 ([`swm_term`](#swm_term)). These are the values of monthly X-11.
- **Filter weights**: the Henderson and seasonal moving-average weights are
  read from tables bundled with the package (`src/seasadj/para/*.dat`). The
  weights for the ends of the series depend only on the length of the filter.
- **Sigma limits** of the extreme-value treatment: the default
  `(1.5, 2.5)` is the monthly X-11 default (it can be changed with `sigma`).

### Differences from X-11 as implemented in X-13ARIMA-SEATS

At periods 12 and 4, the results agree with the X-11 output of
X-13ARIMA-SEATS to within rounding **in the range that has been compared**:

- X-13ARIMA-SEATS Version 1.1 Build 62, with `seasonalma=msr`,
  `sigmalim=(1.5 2.5)` and the automatic Henderson filter, against
  `decompose()` with its default settings. If the preliminary trend is
  negative somewhere, which needs very large jumps in the series,
  `ic_ratio_method="x13"` is needed as well (see
  [Formula of the I/C ratio](#formula-of-the-ic-ratio));
- the multiplicative, additive and log (`mode=logadd`) models;
- no outlier, calendar or other prior adjustment;
- with and without a forecast extension. `seasadj` does not forecast, so the
  forecasts of X-13ARIMA-SEATS were passed as `forecast`;
- the observed periods.

You can check this yourself: [tests/x13_reference/](../tests/x13_reference/README.md)
has ten synthetic monthly and quarterly series with the tables saved by
X-13ARIMA-SEATS. In four of them trend values are replaced as described in
[1.5](#15-warnings), in the same trends as in X-13ARIMA-SEATS. The final components, the weights of the irregular and all
the filter choices agree. Outside this range agreement has not been checked,
and at periods other than 12 and 4 there is nothing to compare with, because
X-11 in X-13ARIMA-SEATS does not accept them.

These differences remain:

- **Some fixed Henderson lengths.** A Henderson filter needs special weights
  at the ends of the series, and these assume a value of the I/C ratio.
  `seasadj` uses one table for each length (assumed ratio 0.001 for 5 and 7
  terms, 1.0 for 9, 3.5 for 13 and 4.5 for 23). X-13ARIMA-SEATS assumes other
  values in three cases, which can arise only when you set `trend_ma`:

  | `period` | `trend_ma` | Assumed by X-13ARIMA-SEATS | Assumed by `seasadj` |
  |---|---|---|---|
  | 4 | 9 | 4.5 | 1.0 |
  | 4 | 13 | 4.5 | 3.5 |
  | 12 | 5 | 1.0 | 0.001 |

  The results then differ, most of all in the trend at the first and last
  points. On the quarterly series of `tests/x13_reference/`, the largest
  difference in the trend was 1.4% with 9 terms and 0.35% with 13 terms, and
  in the seasonally adjusted series 0.18% and 0.11%. On the monthly series
  with 5 terms it was 0.37% and 0.15%. The rule `trend_ma="9-13-23"` at
  period 4 uses the same tables. The default at period 4 (5 or 7 terms) is
  not affected, and neither are the other fixed lengths tested: 7, 9, 13 and
  23 terms at period 12, and 5, 7 and 23 terms at period 4.
- **The assumed I/C ratio is not carried over.** X-13ARIMA-SEATS can keep the
  assumed ratio of one trend for the next one, so that a 13-term filter
  chosen after a 9-term one gets the end weights of the ratio 1.0.
  `seasadj` always uses the ratio that belongs to the length. This can make a
  difference at period 12 with the automatic choice of the length, when 13
  terms are chosen for one trend after 9 or 23 terms for an earlier one. For
  version 2.1.0 we compared 276 runs on artificial series, most of them with
  extreme jumps, using `ic_ratio_method="x13"`. The results differed in 13 of
  them, all of this kind, and agreed within rounding in the other 263. The
  largest difference in the seasonal factors, the adjusted series or the trend
  was between 0.0016% and 4.6% in 11 of the 13, and 16% and 215% in the other
  two, whose level changes about 25-fold within the last tenth of the series.
  Four of the 13 had no replaced trend values, so version 2.0.0 differs from
  X-13ARIMA-SEATS there too.
- **`seasonal_ma` is not X-13's `seasonalma`.** `seasonal_ma` sets the filter
  of the first seasonal factors in each part only, while a fixed `seasonalma`
  applies to every seasonal filter. There is no argument that fixes the final
  seasonal filter.

Versions 1.x differed in more steps; see
[changes-in-2.0.md](changes-in-2.0.md#3-differences-between-1x-and-x-13arima-seats).

### Trend of the log model

With `model="log"`, the final trend carries part of the seasonal movement.
The trend bias correction multiplies the trend by smoothed seasonal factors,
and the Henderson filter used for the smoothing (23 terms at period 12)
leaves about a third of a one-cycle wave. X-13ARIMA-SEATS (`mode=logadd`)
uses the same correction and shows the same effect. The irregular component is affected
in the opposite direction. The seasonally adjusted series is not affected.
If you need the trend, use the multiplicative model.

## 7. Compatibility

Within the 2.x series:

- **Kept**: the arguments of `decompose()` and the fields of
  `Decomposition`, and the numerical results — the same input on the same
  platform gives bit-identical results in every 2.x release. There is one
  exception, a bug fix in 2.1.0: where the estimated trend was zero or negative
  (multiplicative and log models), the results differ from 2.0.0. `decompose()`
  issues a [warning](#15-warnings) for these series.
- **Not kept**: the contents of `Decomposition.internals` and the wording of
  `diagnostics["log"]`.

Version 2.0 changed the numerical results of 1.x; see
[changes-in-2.0.md](changes-in-2.0.md).
