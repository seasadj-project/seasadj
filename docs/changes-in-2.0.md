# Changes in 2.0

**Version 2.0 gives different numbers from 1.x for the same input.** It follows
the X-11 procedure of X-13ARIMA-SEATS step by step, where 1.x left some steps
out or did them in another way. For monthly and quarterly data the results now
agree with those of X-13ARIMA-SEATS to within rounding, in the range that has
been compared (see [api.md][api-x13]).

This page is for users of 1.x: what to check when upgrading, how much the
results move, how 1.x differed from X-13ARIMA-SEATS, and two known issues of
1.x. It stays here for anyone who still has results made with 1.x.

- [1. Upgrading from 1.x](#1-upgrading-from-1x)
- [2. How much the results change](#2-how-much-the-results-change)
- [3. Differences between 1.x and X-13ARIMA-SEATS](#3-differences-between-1x-and-x-13arima-seats)
- [4. Known issues in 1.x](#4-known-issues-in-1x)

## 1. Upgrading from 1.x

There is no option that brings back the 1.x calculation. If you need the
numbers of 1.x, for example to finish work that has already been published,
stay on it:

```
pip install "seasadj<2"
```

Existing calls of `decompose()` run without changes, apart from the cases
marked "error" below.

| | 1.x | 2.0 |
|---|---|---|
| Numerical results | | Different for practically every series |
| `first_position` | Had no effect on the result, except occasionally through the choice of the seasonal filter | **Has an effect**: the five-cycle windows of the extreme-value treatment start at cycle position 1. If your data do not start at position 1 and you left it at `1`, set it now |
| Shortest series | 20 observations, and the minimum that depends on `period` | The same, and at least 23 values including the forecast extension. Shorter input is an **error** |
| `ft_o` | 1 or larger | Only `1`; any other value is an **error**. Use `first_position` for data that start in the middle of a cycle, and remove values you want to leave out from `data` |
| Trend filter | 9, 13 or 23 terms at every period | 5 or 7 terms at period 4, otherwise 9, 13 or 23. The new argument `trend_ma` (`--trend-ma`) selects the rule or a fixed length |
| `diagnostics["msr_ratio"]` | `inf` when the seasonal factors did not change | `999.99` in that case; `nan` when there are fewer than five complete cycles of observations |
| `diagnostics["msr_count"]` | At most 6 | No fixed limit: cycles are dropped until a filter is chosen or fewer than five are left |
| `diagnostics["bias_sig"]` (log model) | From the final irregular over the observed values | From the irregular of part C, forecast extension included |
| New keys of `diagnostics` | | `h_terms_all`, `sum_ratios_all`, `irregular_extremes` |
| File mode: weight files | Read from `para/` in the working directory if present | Always the ones in the package; **`para/` in the working directory is ignored**, without a warning |
| File mode: parameters | 13 blocks, A to M | An optional 14th block, N (`trend_ma`). Files with 13 blocks still work |
| File mode: output | 20 files | 25 files; `o26` to `o30` are new. The names and the format of the others are the same |

## 2. How much the results change

The examples use the default settings, and the percentages are absolute
relative changes from 1.1.3 to 2.0.

**Daily series.** The seven countries of the COVID-19 example
([examples/](../examples/README.md)): daily case counts, 468 days, `period=7`,
no pre-adjustment. These are noisy series, and the largest changes are single
days.

| Country | Henderson terms of the final trend | Seasonally adjusted: median | largest | Trend: median | largest |
|---|---|---|---|---|---|
| Germany | 23 → 13 | 1.00% | 18.4% | 1.95% | 14.5% |
| Indonesia | 23 → 13 | 0.61% | 4.5% | 1.92% | 11.8% |
| Iran | 13 → 13 | 0.22% | 3.5% | 0.28% | 8.0% |
| Japan | 13 → 13 | 0.62% | 7.7% | 0.50% | 14.5% |
| Russia | 13 → 9 | 0.15% | 6.6% | 0.31% | 8.4% |
| United Kingdom | 23 → 13 | 0.89% | 9.5% | 1.91% | 16.3% |
| United States | 13 → 13 | 0.44% | 3.8% | 0.66% | 9.4% |

The final seasonal filter is 3x5 in both versions for all seven. The number of
Henderson terms falls because 2.0 chooses it after the extreme values of the
irregular have been removed.

**Monthly and quarterly series.** The six synthetic series of
[tests/x13_reference/](../tests/x13_reference/README.md), compared with the
output of X-13ARIMA-SEATS Version 1.1 Build 62 over the observed periods. For
the additive model the difference is divided by the mean of the series.

| Series | Seasonally adjusted, 1.1.3: median | largest | Trend, 1.1.3: median | largest | 2.0, both |
|---|---|---|---|---|---|
| `X1` monthly, multiplicative | 0.13% | 0.54% | 0.14% | 1.8% | within rounding |
| `X2` monthly, additive | 0.053% | 0.40% | 0.13% | 1.1% | within rounding |
| `X3` monthly, log | 0.12% | 0.65% | 0.098% | 1.1% | within rounding |
| `X4` monthly, multiplicative, 106 months | 0.15% | 8.5% | 0.23% | 2.8% | within rounding |
| `X5` quarterly, multiplicative | 0.14% | 0.58% | 0.52% | 1.9% | within rounding |
| `X6` quarterly, additive | 0.043% | 0.21% | 0.070% | 0.30% | within rounding |

"Within rounding" means a relative difference below 1e-13 here. `X4` runs into
the [first known issue](#3x9-filter-on-series-shorter-than-10-cycles) of 1.x.
Other series can change more or less than these.

## 3. Differences between 1.x and X-13ARIMA-SEATS

At period 12, 1.x followed the X-11 procedure but did not reproduce the X-11
output of X-13ARIMA-SEATS exactly. These are the main steps that differed; 2.0
does all of them as X-13ARIMA-SEATS does.

| Step | X-13ARIMA-SEATS, and `seasadj` 2.0 | `seasadj` 1.x |
|---|---|---|
| Five-year windows for the standard deviation (sigma) in the extreme-value replacement | Calendar years. An incomplete year at either end is added to the nearest five complete years | Cycles counted from the first SI ratio. An incomplete cycle at the end counts as one of the five |
| Values left out when sigma is computed again | Values that got zero weight in the first round, judged by the window of their own year. The same values are left out of every window | Judged separately in each window, against that window's own sigma. A value can be left out of one window and kept in another |
| Replacement value when fewer than four ratios at a cycle position have full weight | The simple average of all the SI ratios at that position, extreme ones included | The weighted average of the ratio itself and the full-weight ratios there are |
| Henderson filter of the first Henderson trend (part B) | Never 23 terms: 13 are used instead. 23 terms are possible only in later trends | 9, 13 or 23 terms, the same rule as for the final trend |
| Extreme values of the irregular component | Weights for the irregular (tables B17 and C17) are used to modify the original series before the next iteration. The final trend is estimated from the modified seasonally adjusted series | No such step. Only SI ratios are replaced, and the final trend is estimated from the unmodified seasonally adjusted series |
| Seasonal component in the moving seasonality ratio (MSR) | 7-term simple moving average of the SI ratios at the same cycle position | 3x3 moving average. The MSR comes out lower than in X-13ARIMA-SEATS, so shorter seasonal filters are chosen more readily |

At period 4 the Henderson filters differed as well: X-13ARIMA-SEATS uses 5 or 7
terms for quarterly series, 1.x used 9, 13 or 23 terms at every period.

Smaller differences came from the filter weights, which 1.x stored with three
decimals, from the treatment of the series ends, and in the log model from the
irregular used for the trend bias correction.

## 4. Known issues in 1.x

Both are fixed in 2.0. There will be no fix for 1.x, because it would change
the numerical results of 1.x.

### 3x9 filter on series shorter than 10 cycles

When the final seasonal filter is 3x9 (`swm_term` is 9) and the series,
including any forecasts, has fewer than 10 complete cycles, the filter
weights near the middle of the series do not add up to 1, and the results
are wrong there. No error or warning is given. In tests with artificial
monthly series, the seasonally adjusted values were off by up to 5.8% at 96
observations and up to 2% at 108 to 114 observations.

This is rare, because 1.x seldom chooses 3x9. To check a result made with 1.x,
look at `swm_term` in the diagnostics. If it is 9 and the series is this short,
do not use the result; a series of 10 or more complete cycles is not affected.
The 3x3 and 3x5 filters are not affected.

### 23-term filter on fewer than 23 values

When the series, including any forecasts, has only 20 to 22 values and the
23-term Henderson filter is chosen (see `h_terms` in the diagnostics), the
trend filter reads zeros beyond the end of the series. No error or warning is
given. Applied to a constant level of 100, the filter returned values up to
103.1 at 20 observations. This can happen only at period 2, and at period 3
with `replace_extreme=False`; at other periods such short series are
rejected. Version 2.0 requires at least 23 values.

[api-x13]: api.md#differences-from-x-11-as-implemented-in-x-13arima-seats
