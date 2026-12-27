"""Pythonic API: decompose() and the Decomposition result.

This module never touches the filesystem for input/output (only the
bundled para/ weight files, read-only). It normalizes plain Python
sequences into the 1-based arrays the ported core expects, runs the same
_pipeline() as run() (file mode), and converts the result back to
0-based lists.
"""

import io
import math
import operator
import warnings
from contextlib import redirect_stdout
from dataclasses import dataclass, field

from . import var
from .ftn import alloc
from .main import _pipeline, _weight_paths
from .reg import (SeasadjError, SeasadjWarning, abort_run, check_total_length,
                  det_hol_core, det_ao_core, det_ls_core)

_MODEL_CODES = {"multiplicative": 0, "additive": 1, "log": 2}
_TREND_RULES = {"9-13-23": 1, "5-7": 2}
_IC_METHODS = {"absolute": 0, "x13": 1}


@dataclass
class Decomposition:
    """Result of decompose(). All series are plain 0-based lists.

    n_total = n_observed + n_forecast (the Fortran adj_on): observed,
    prior_adjusted, trend, seasonal, irregular, adjusted and the effect
    series all run over the observed period plus any forecast extension;
    index n_observed onward is the forecast-extension period.

    Identities (within floating-point rounding):
      multiplicative / log : prior_adjusted ~= trend * seasonal * irregular
      additive              : prior_adjusted ~= trend + seasonal + irregular

    `internals` holds intermediate series of the X-11 procedure, whose
    parts B, C and D repeat the same steps: TC1, SI1, S1, TC2, ... are those
    of part B, C1 and D1 the inputs of parts C and D, wIb and wIc the weights
    that lead to them, and SI3 the SI ratios behind the final seasonal
    factors. Series-edge entries that have no valid value are padded:
    0.0 for the multiplicative/log model, -999.0 for the additive model,
    and 1.0 for weight series (matches the file-mode output convention).
    `internals` is exposed for inspection and diagnostics; its keys and
    contents are an implementation detail and are not covered by any
    backward-compatibility guarantee.
    """

    observed: list
    prior_adjusted: list
    trend: list
    seasonal: list
    irregular: list
    adjusted: list
    holiday_effect: list
    ao_effect: list
    ls_effect: list
    n_observed: int
    n_forecast: int
    period: int
    model: str
    diagnostics: dict = field(default_factory=dict)
    internals: dict = field(default_factory=dict)


def _as_int(value, name, minimum, requirement):
    """Return `value` as a Python int. Integer types such as numpy.int64 are
    accepted (via operator.index); floats and bools are rejected, with a
    message that tells a wrong type from a wrong value."""
    if isinstance(value, bool):
        raise SeasadjError(f"{name} must be an integer (got bool)")
    try:
        v = operator.index(value)
    except TypeError:
        raise SeasadjError(
            f"{name} must be an integer (got {type(value).__name__})") from None
    if minimum is not None and v < minimum:
        raise SeasadjError(f"{name} must be {requirement} (got {v})")
    return v


def _as_finite_float(value, name):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise SeasadjError(f"{name} must be a number (got {value!r})") from None
    if not math.isfinite(v):
        raise SeasadjError(f"{name} must be a finite number (got {value!r})")
    return v


def _fill_1based(seq, max_t, name):
    """Copy a plain sequence into a fresh 1-based array. Mirrors read_data's
    guards (reg.read_data): too many values, and missing (NaN) or infinite
    values; reworded for an in-memory argument rather than a file. Indices in
    messages are 0-based, as the caller counts them."""
    try:
        items = list(seq)
    except TypeError:
        raise SeasadjError(f"{name} must be a sequence of numbers") from None
    n = len(items)
    if n > max_t:
        abort_run(f"{name} has too many observations: {n} given, but at most"
                  f" {max_t} (including any forecast) can be adjusted at once;"
                  " use a shorter span of the series")
    arr = alloc(max_t)
    for i, item in enumerate(items):
        try:
            v = float(item)
        except (TypeError, ValueError):
            raise SeasadjError(
                f"{name} contains a value that is not a number at index {i}"
                f" ({item!r})") from None
        if not math.isfinite(v):
            raise SeasadjError(
                f"{name} contains a missing value (NaN) or an infinity at"
                f" index {i}; fill or remove missing values before calling"
                " decompose()")
        arr[i + 1] = v
    return arr, n


def _trend_ma_code(value):
    """The code of trend_ma (parameter N of the file mode, see st2.det_het)."""
    if value is None:
        return 0
    if isinstance(value, str):
        if value in _TREND_RULES:
            return _TREND_RULES[value]
    elif not isinstance(value, bool):
        try:
            v = operator.index(value)
        except TypeError:
            v = 0
        if v in (5, 7, 9, 13, 23):
            return v
    raise SeasadjError("trend_ma must be None, '9-13-23', '5-7' or one of the"
                       f" integers 5, 7, 9, 13, 23 (got {value!r})")


def _trend_warning(trend_fixed):
    """Text of the warning for trend_fixed, a list of (table, 0-based
    indices) that is not empty."""
    parts = []
    for table, idx in trend_fixed:
        where = ", ".join(str(i) for i in idx[:10])
        if len(idx) > 10:
            where += ", ..."
        noun = "value" if len(idx) == 1 else "values"
        parts.append(f"{table}: {len(idx)} {noun} (index {where})")
    return ("the estimated trend was zero or negative at some points, and those"
            " values were replaced from the nearest positive ones; "
            + "; ".join(parts)
            + ". Outliers, level shifts or poor forecasts are common causes:"
            " consider prior adjustment (ao_effect, ls_effect) and check the"
            " forecast, if any")


def decompose(
    data,
    period,
    *,
    first_position=1,
    model="multiplicative",
    forecast=None,
    holiday_effect=None,
    holiday_regressor=None,
    holiday_coef=0.0,
    ao_effect=None,
    ls_effect=None,
    seasonal_ma=3,
    trend_ma=None,
    ic_ratio_method="absolute",
    replace_extreme=True,
    sigma=(1.5, 2.5),
    ft_o=1,
    verbose=False,
):
    """Decompose a time series into trend, seasonal and irregular components
    (X-11 style, generalized to an arbitrary cycle length).

    Parameters (Fortran i00_inp.dat block / name in parenthesis):

      data               (required) : observed values, any sequence of
                                       numbers (list/tuple/np.ndarray/
                                       pd.Series). (i01_org_ser.dat)
      period             (required) : length of the seasonal cycle, e.g. 7
                                       for a day-of-week cycle in daily data.
                                       Must be 2 or larger. (G term)
      first_position=1              : the cycle position of data[0]
                                       (1..period), e.g. 4 for monthly data
                                       that start in April. The 5-cycle
                                       windows used to find extreme values are
                                       cut at position 1, and only complete
                                       cycles are used to choose the seasonal
                                       filter, so a wrong value can change the
                                       result. (A ini_o_day)
      model="multiplicative"        : "multiplicative", "additive" or "log".
                                       (M model)
      forecast=None                 : forecast-extension values (e.g. from
                                       an X-13ARIMA-SEATS RegARIMA run), to
                                       extend the trend/seasonal estimate
                                       past the observed period.
                                       (B forecasting + i02_fct_ser.dat)
      holiday_effect=None           : holiday prior-adjustment factor per
                                       period (multiplicative: ~1; additive:
                                       ~0). (C reg_hol + i04_hol_eff.dat)
      holiday_regressor=None        : holiday regression variable; required
                                       when holiday_effect and forecast are
                                       both given (used to extend the
                                       holiday effect over the forecast
                                       period). (i03_hol_reg.dat)
      holiday_coef=0.0              : holiday regression coefficient.
                                       (D hol_reg_p)
      ao_effect=None                : additive-outlier prior-adjustment
                                       factor. (E reg_ao + i05_aol_eff.dat)
      ls_effect=None                : level-shift prior-adjustment factor.
                                       (F reg_ls + i06_lvs_eff.dat)
      seasonal_ma=3                 : initial seasonal moving average term,
                                       3, 5 or 9 (3x3/3x5/3x9). (H iwm_term)
      trend_ma=None                 : terms of the Henderson trend filters.
                                       None: the rule "5-7" when period is 4,
                                       "9-13-23" otherwise. "9-13-23" or
                                       "5-7": that rule whatever the period
                                       (the length is chosen by the I/C
                                       ratio). 5, 7, 9, 13 or 23: that length
                                       throughout. (N trend_ma)
      ic_ratio_method="absolute"    : how the I/C ratio that chooses the
                                       trend filter measures changes, in the
                                       multiplicative model. "absolute"
                                       (recommended): abs(x[t]/x[t-1] - 1).
                                       "x13": abs(x[t] - x[t-1]) / x[t-1], as
                                       in X-13ARIMA-SEATS. Apart from
                                       rounding, they differ only if the
                                       preliminary trend is negative
                                       somewhere: the terms of "x13" are then
                                       negative there and can cancel others.
                                       No effect on the other models.
      replace_extreme=True          : X-11 extreme-value treatment (of the SI
                                       ratios and of the irregular).
                                       (J rep_si)
      sigma=(1.5, 2.5)              : (lower, upper) sigma limits of the
                                       extreme-value treatment.
                                       (K sig_l, L sig_u)
      ft_o=1                        : only 1 is accepted; use
                                       first_position for data that start in
                                       the middle of a cycle. (I ft_o)
      verbose=False                 : if True, print the same progress lines
                                       as the file-mode CLI; otherwise they
                                       are captured into
                                       diagnostics["log"] instead.

    Issues a SeasadjWarning if the estimated trend was zero or negative
    somewhere (multiplicative and log models). Those values are replaced from
    the nearest positive ones, as X-13ARIMA-SEATS does, and the calculation
    goes on; diagnostics["trend_fixed"] lists them.

    Returns a Decomposition. Raises SeasadjError on invalid input (same
    conditions as the file-mode parameter/data validation), most commonly:

      - `data` (or `forecast`) too short: fewer than 20 observations,
        fewer than 23 values with the forecast, or fewer than
        `period * (seasonal_ma + 3)` (more if `replace_extreme=True`).
      - too long: `data` and `forecast` together may hold at most 7300
        values (max_t). See docs/api.md for the details of both limits.
      - `data`, `forecast` or any of the `*_effect` arguments contains a
        non-positive value, for `model="multiplicative"` or `"log"` (the
        additive model accepts zero/negative values).
      - `data`, `forecast` or any of the `*_effect` / `holiday_regressor`
        arguments contains a missing value (NaN) or an infinity, or
        `holiday_coef` / `sigma` is not finite.
      - a series with no variation (e.g. a constant series): the trend
        filter cannot be selected.
      - an out-of-range or wrongly typed argument, e.g. `period < 2`,
        `period=7.0` (integer types such as numpy.int64 are accepted),
        `first_position` not in `1..period`, `seasonal_ma` not in
        `(3, 5, 9)`, `ft_o` other than 1, an unknown `trend_ma`, or `sigma`
        that is not a (lower, upper) pair.

    Nothing is written to standard output when the input is invalid, whatever
    `verbose` is.

    Validation reports the *first* failure it finds and checks data length
    before checking that values are positive — so on data that is both too
    short and non-positive, the length error is raised, not the sign one.

    Example::

        from seasadj import decompose

        result = decompose(daily_counts, period=7, first_position=3)
        print(result.trend[-1], result.seasonal[-1])
    """
    period = _as_int(period, "period", 2, "2 or larger")
    term = period

    first_position = _as_int(first_position, "first_position", 1,
                             "between 1 and period")
    if first_position > term:
        raise SeasadjError("first_position must be between 1 and period"
                           f" (got {first_position})")

    if not isinstance(model, str) or model not in _MODEL_CODES:
        raise SeasadjError("model must be 'multiplicative', 'additive' or 'log'"
                          " (numeric 0/1/2 is not accepted)")
    model_code = _MODEL_CODES[model]

    seasonal_ma = _as_int(seasonal_ma, "seasonal_ma", None, "")
    if seasonal_ma not in (3, 5, 9):
        raise SeasadjError(f"seasonal_ma must be 3, 5 or 9 (got {seasonal_ma})")

    trend_ma = _trend_ma_code(trend_ma)

    if not isinstance(ic_ratio_method, str) or ic_ratio_method not in _IC_METHODS:
        raise SeasadjError("ic_ratio_method must be 'absolute' or 'x13'"
                           f" (got {ic_ratio_method!r})")
    ic_method = _IC_METHODS[ic_ratio_method]

    ft_o = _as_int(ft_o, "ft_o", None, "")
    if ft_o != 1:
        raise SeasadjError(f"ft_o must be 1 (got {ft_o}); for data that start"
                           " in the middle of a cycle use first_position, and"
                           " to leave out the first values remove them from"
                           " data")

    holiday_coef = _as_finite_float(holiday_coef, "holiday_coef")

    rep_si = 1 if replace_extreme else 0
    try:
        sig_l, sig_u = sigma
    except (TypeError, ValueError):
        raise SeasadjError("sigma must be a pair (lower, upper), e.g."
                           " (1.5, 2.5)") from None
    sig_l = _as_finite_float(sig_l, "sigma[0] (lower)")
    sig_u = _as_finite_float(sig_u, "sigma[1] (upper)")
    if rep_si == 1:
        if sig_l <= 0.0:
            raise SeasadjError("sigma[0] (lower) must be positive")
        if sig_u <= sig_l:
            raise SeasadjError("sigma[1] (upper) must be larger than sigma[0]")

    if holiday_effect is not None and forecast is not None and holiday_regressor is None:
        raise SeasadjError("holiday_regressor is required when holiday_effect"
                          " and forecast are both given (to extend the"
                          " holiday effect over the forecast period)")

    max_t = var.max_t

    obs, max_on = _fill_1based(data, max_t, "data")

    if forecast is not None:
        lead_o, lead_on = _fill_1based(forecast, max_t, "forecast")
        forecasting = 1
    else:
        lead_o, lead_on = alloc(max_t), 0
        forecasting = 0

    check_total_length(max_t, max_on, lead_on)

    reg_hol = 1 if holiday_effect is not None else 0
    if reg_hol == 1:
        hol_eff, hol_eff_n = _fill_1based(holiday_effect, max_t, "holiday_effect")
    else:
        hol_eff, hol_eff_n = alloc(max_t), 0
    if holiday_regressor is not None:
        hol_regdat, hol_regdat_n = _fill_1based(holiday_regressor, max_t, "holiday_regressor")
    else:
        hol_regdat, hol_regdat_n = None, 0
    hol_eff_n = det_hol_core(reg_hol, hol_eff, hol_eff_n, hol_regdat, hol_regdat_n,
                             holiday_coef, max_on, lead_on, model_code)

    reg_ao = 1 if ao_effect is not None else 0
    if reg_ao == 1:
        ao_eff, ao_eff_n = _fill_1based(ao_effect, max_t, "ao_effect")
    else:
        ao_eff, ao_eff_n = alloc(max_t), 0
    ao_eff_n = det_ao_core(reg_ao, ao_eff, ao_eff_n, max_on, lead_on, model_code)

    reg_ls = 1 if ls_effect is not None else 0
    if reg_ls == 1:
        ls_eff, ls_eff_n = _fill_1based(ls_effect, max_t, "ls_effect")
    else:
        ls_eff, ls_eff_n = alloc(max_t), 0
    ls_eff_n = det_ls_core(reg_ls, ls_eff, ls_eff_n, max_on, lead_on, model_code)

    weights = _weight_paths()

    log_buf = io.StringIO()
    if verbose:
        r = _pipeline(max_t, term, seasonal_ma, ft_o, rep_si, sig_l, sig_u,
                      model_code, forecasting, first_position, max_on, lead_on,
                      obs, lead_o, hol_eff, hol_eff_n, ao_eff, ao_eff_n,
                      ls_eff, ls_eff_n, trend_ma, ic_method, weights)
    else:
        with redirect_stdout(log_buf):
            r = _pipeline(max_t, term, seasonal_ma, ft_o, rep_si, sig_l, sig_u,
                          model_code, forecasting, first_position, max_on,
                          lead_on, obs, lead_o, hol_eff, hol_eff_n, ao_eff,
                          ao_eff_n, ls_eff, ls_eff_n, trend_ma, ic_method,
                          weights)

    trend_fixed = [(table, [i - 1 for i in pos])
                   for (table, pos) in r.trend_fixed]
    if trend_fixed:
        warnings.warn(_trend_warning(trend_fixed), SeasadjWarning,
                      stacklevel=2)

    si_replaced = ([(r.rep1_cnt, r.rep1_checked), (r.rep2_cnt, r.rep2_checked)]
                  if r.rep1_printed or r.rep2_printed else [])

    diagnostics = {
        "h_terms": [r.ih_term, r.fh_term],
        "sum_ratios": [r.ih_ratio, r.fh_ratio],
        "h_terms_all": r.h_terms_all,
        "sum_ratios_all": r.sum_ratios_all,
        "irregular_extremes": r.irregular_extremes,
        "swm_term": r.swm_term,
        "msr_ratio": r.msr_ratio,
        "msr_count": r.msr_count,
        "si_replaced": si_replaced,
        "bias_sig": r.bias_sig,
        "trend_fixed": trend_fixed,
        "log": log_buf.getvalue(),
    }

    # internals: 1-based -> 0-based, using each series' own valid length
    # (the series-edge padding convention -- 0.0/-999.0/w=1.0 -- is the same
    # as the corresponding file output; see docs/file-formats.md)
    internals = {
        "TC1": r.TC1[1:r.adj_on + 1],
        "SI1": r.SI1[1:r.adj_on + 1],
        "w1": r.w1[1:r.adj_on + 1],
        "SI1r": r.SI1r[1:r.adj_on + 1],
        "S1p": r.S1p[1:r.S1p_n + 1],
        "S1": r.S1[1:r.S1_n + 1],
        "A1": r.A1[1:r.A1_n + 1],
        "TC2": r.TC2[1:r.TC2_n + 1],
        "SI2": r.SI2[1:r.SI2_n + 1],
        "w2": r.w2[1:r.w2_n + 1],
        "SI2r": r.SI2r[1:r.SI2r_n + 1],
        "wIb": r.wIb[1:r.wIb_n + 1],
        "C1": r.C1[1:r.C1_n + 1],
        "wIc": r.wIc[1:r.wIc_n + 1],
        "D1": r.D1[1:r.D1_n + 1],
        "SI3": r.SI3[1:r.SI3_n + 1],
        "S2p": r.S2p[1:r.S2p_n + 1],
        "ft_SI1": r.ft_SI1,
    }

    return Decomposition(
        observed=obs[1:max_on + 1],
        prior_adjusted=r.adj_o[1:r.adj_on + 1],
        trend=r.TC3[1:r.TC3_n + 1],
        seasonal=r.S2[1:r.S2_n + 1],
        irregular=r.I3[1:r.I3_n + 1],
        adjusted=r.A2[1:r.A2_n + 1],
        holiday_effect=hol_eff[1:r.adj_on + 1],
        ao_effect=ao_eff[1:r.adj_on + 1],
        ls_effect=ls_eff[1:r.adj_on + 1],
        n_observed=max_on,
        n_forecast=lead_on,
        period=term,
        model=model,
        diagnostics=diagnostics,
        internals=internals,
    )
