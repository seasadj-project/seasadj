"""The replacement of trend values that are not positive (st2.fix_trend), its
warning, and the choice of the I/C ratio (ic_ratio_method)."""

import math
import os
import warnings

import pytest

import seasadj
from seasadj import SeasadjError, SeasadjWarning, decompose
from seasadj.main import _weight_paths
from seasadj.st2 import det_het, fix_trend, hmv_ave

TABLES = ["B7", "C7", "D7", "D12"]


def step(n1=60, n2=60, high=25.0):
    """A positive series with one large level shift."""
    return [1.0] * n1 + [high] * n2


def peak(n, period, height):
    """A mildly growing series with one high position in every cycle."""
    return [100 * (1 + 0.002 * i) * (height if i % period == 0 else 1)
            * (1 + 0.01 * math.sin(i * i)) for i in range(n)]


def smooth(n, period):
    return [(100 + 0.05 * i) * (1 + 0.2 * math.sin(2 * math.pi * i / period))
            * (1 + 0.01 * math.sin(1.7 * i + 0.3)) for i in range(n)]


def silent(*args, **kwargs):
    """decompose() ; any warning is an error."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return decompose(*args, **kwargs)


# ---------------------------------------------------------------- fix_trend

@pytest.mark.parametrize("values, max_on, expected, fixed", [
    ([2, -1, -1, 10], 4, [2, 6, 8, 10], [2, 3]),     # replaced values count
    ([-1, 0, 4, 5], 4, [4, 4, 4, 5], [1, 2]),        # start ; 0 is replaced
    ([4, 5, -1, -2], 4, [4, 5, 5, 5], [3, 4]),       # end
    ([4, -1, 8], 2, [4, 4, 8], [2]),                 # 8 is a forecast
    ([4, 6, -1, 8, -1], 2, [4, 6, 6, 8, 8], [3, 5]),  # inside the forecast
    ([1, 2, 3], 3, [1, 2, 3], []),
])
def test_fix_trend(values, max_on, expected, fixed):
    x = [0.0] + [float(v) for v in values]
    assert fix_trend(max_on, len(values), x) == fixed
    assert x[1:] == expected


@pytest.mark.parametrize("values, max_on", [([-1, 0, -2], 3), ([-1, -1, 5], 2)])
def test_fix_trend_without_a_positive_observed_value(values, max_on):
    with pytest.raises(SeasadjError, match="no positive value"):
        fix_trend(max_on, len(values), [0.0] + [float(v) for v in values])


# ------------------------------------------------- correction in decompose()

@pytest.mark.parametrize("method", ["absolute", "x13"])
@pytest.mark.parametrize("replace_extreme", [True, False])
@pytest.mark.parametrize("trend_ma", [None, 9, 13, 23])
def test_multiplicative_trend_becomes_positive(trend_ma, replace_extreme, method):
    with pytest.warns(SeasadjWarning) as record:
        r = decompose(step(), 12, trend_ma=trend_ma, ic_ratio_method=method,
                      replace_extreme=replace_extreme)
    assert len(record) == 1
    # points to the caller (Windows : the case of the drive letter can differ)
    assert os.path.normcase(record[0].filename) == os.path.normcase(__file__)

    for series in (r.trend, r.adjusted, r.irregular, r.seasonal,
                   r.internals["TC2"]):
        assert all(math.isfinite(v) and v > 0 for v in series)
    for x, t, s, i in zip(r.prior_adjusted, r.trend, r.seasonal, r.irregular):
        assert t * s * i == pytest.approx(x, rel=1e-12)

    fixed = r.diagnostics["trend_fixed"]
    tables = [table for table, _ in fixed]
    assert tables and tables == [t for t in TABLES if t in tables]
    message = str(record[0].message)
    for table, idx in fixed:
        assert idx == sorted(idx) and 0 <= idx[0] and idx[-1] < len(r.trend)
        assert f"{table}: {len(idx)} value" in message
        assert f"(index {idx[0]}" in message
    # X-11 trends do not reach far from the step
    assert all(40 <= i < 80 for _, idx in fixed for i in idx)


def test_indices_are_those_of_the_replaced_values():
    """In D12 the values given are the means of their neighbours."""
    with pytest.warns(SeasadjWarning):
        r = decompose(step(), 12, trend_ma=23)
    idx = dict(r.diagnostics["trend_fixed"])["D12"]
    t = r.trend
    last = idx[-1]
    assert t[last] == (t[last + 1] + t[last - 1]) / 2.0


@pytest.mark.parametrize("period, height", [(4, 10), (7, 30), (12, 30)])
def test_log_model_corrects_the_final_trend_only(period, height):
    with pytest.warns(SeasadjWarning, match="D12"):
        r = decompose(peak(max(60, 10 * period), period, height), period,
                      model="log")
    assert [table for table, _ in r.diagnostics["trend_fixed"]] == ["D12"]
    assert min(r.trend) > 0 and min(r.irregular) > 0
    for a, t, i in zip(r.adjusted, r.trend, r.irregular):
        assert i == a / t          # redefined with the replaced trend


@pytest.mark.parametrize("replace_extreme", [True, False])
@pytest.mark.parametrize("trend_ma", [None, 5, 9, 13, 23])
@pytest.mark.parametrize("period", [2, 3, 5, 7, 24])
def test_other_periods(period, trend_ma, replace_extreme):
    """A step to 25 times the level, with forecasts at the higher level."""
    x = step(100, 100)
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        r = decompose(x, period, trend_ma=trend_ma, forecast=[25.0] * period,
                      replace_extreme=replace_extreme)
    fixed = r.diagnostics["trend_fixed"]
    assert len(record) == bool(fixed)
    assert min(r.trend) > 0 and min(r.adjusted) > 0 and min(r.irregular) > 0
    # in one of these cases the trend is positive without a correction
    assert fixed or (period, trend_ma, replace_extreme) == (24, 13, False)


# The trend of the quarterly series X9 of x13_reference with the default
# ic_ratio_method. It was made by a separate trial of the correction on
# version 2.0.0, before the correction was written here.
QUARTERLY_TREND = [
    4.505198251430194, 3.895135951026596, 5.344551500224175,
    6.595992623119994, 4.181521330873446, 0.8492497015715395,
    1.165195818331827, 1.4811419350921144, 9.087376099095065,
    13.425970961183186, 9.567114721736473, 3.927682512383039,
    2.2423542231505067, 1.8314157635963157, 1.8882235513382393,
    2.695821816210063, 3.78033475934797, 3.491646524889986,
    3.3893561322011387, 3.9416363048341587, 2.290376342065861,
    0.6751833974947848, 4.0305703493773315, 5.950389022835192,
    3.3988602292331422, 0.9225889515079966, 1.2518931657626715,
    1.5141842099795344, 2.1507423219787176, 2.6725489964021523,
    1.7893848632319143, 0.8032291769427373,
]


def test_quarterly_series_with_the_default_method():
    """In version 2.0.0 six adjusted values were negative (lowest -2.82)."""
    x = [3, 5, 1, 20, 2, 1, 1, 1, 5, 20, 2, 10, 1, 2, 1, 2,
         10, 3, 1, 10, 1, 1, 1, 20, 1, 1, 1, 1, 2, 2, 1, 1]
    with pytest.warns(SeasadjWarning):
        r = decompose(x, 4)
    # X-13 takes 7 terms at the end (X9) : its ratio is that of ic_ratio_method="x13"
    assert r.diagnostics["h_terms_all"] == [5, 7, 5, 5]
    assert r.trend == pytest.approx(QUARTERLY_TREND, rel=1e-10)
    assert min(r.adjusted) > 0 and min(r.irregular) > 0


@pytest.mark.parametrize("options", [
    {}, {"trend_ma": 23}, {"replace_extreme": False}, {"ic_ratio_method": "x13"}])
@pytest.mark.parametrize("period", [4, 5, 7, 12])
def test_additive_model_is_never_corrected(period, options):
    r = silent([v - 13.0 for v in step()], period, model="additive", **options)
    assert min(r.trend) < 0
    assert r.diagnostics["trend_fixed"] == []


def test_additive_trend_may_be_negative():
    r = silent([v - 13.0 for v in step()], 12, model="additive")
    assert min(r.trend) < 0
    assert r.diagnostics["trend_fixed"] == []


@pytest.mark.parametrize("model", ["multiplicative", "additive", "log"])
@pytest.mark.parametrize("period", [4, 7, 12])
def test_no_warning_without_correction(period, model):
    r = silent(smooth(150, period), period, model=model)
    assert r.diagnostics["trend_fixed"] == []


# ---------------------------------------------------------- ic_ratio_method

def _ratio(method, term, values):
    n = len(values)
    w = _weight_paths()
    hw = [w[k] for k in ("h5", "h7", "h9", "h13", "h23")]
    a = [0.0] + values
    _, ratio = det_het(n + 1, n, term, 2, 0, method, n, a, *hw, 0)
    t = [0.0] * (n + 2)
    h = 5 if term == 4 else 13
    hmv_ave(n + 1, n, a, h, t, *hw)
    i = [0.0] + [a[k] / t[k] for k in range(1, n + 1)]
    return ratio, t, i, range(h // 2 + 2, n - h // 2 + 1)


def test_the_two_formulas_of_the_ratio(capsys):
    values = step(20, 20)
    r0, t, i, span = _ratio(0, 4, values)
    r1 = _ratio(1, 4, values)[0]
    assert min(t[1:-1]) < 0

    def total(x, signed):
        return sum(abs(x[k] - x[k - 1]) / (x[k - 1] if signed else abs(x[k - 1]))
                   for k in span)

    assert r0 == pytest.approx(3 * total(i, False) / total(t, False), rel=1e-9)
    assert r1 == pytest.approx(3 * total(i, True) / total(t, True), rel=1e-9)
    assert r0 > 0 and abs(r0 - r1) > 0.1


def test_the_ratios_agree_for_a_positive_trend(capsys):
    values = smooth(80, 7)
    assert _ratio(0, 7, values)[0] == pytest.approx(_ratio(1, 7, values)[0],
                                                    rel=1e-9)


def test_absolute_is_the_default():
    with pytest.warns(SeasadjWarning):
        a = decompose(step(), 12)
        b = decompose(step(), 12, ic_ratio_method="absolute")
    assert a == b


@pytest.mark.parametrize("model", ["additive", "log"])
def test_the_method_has_no_effect_on_the_other_models(model):
    x = smooth(120, 7)
    assert silent(x, 7, model=model) == silent(x, 7, model=model,
                                               ic_ratio_method="x13")


@pytest.mark.parametrize("value", ["X13", "", None, 0, 1, True, ["x13"]])
def test_invalid_method(value):
    with pytest.raises(SeasadjError, match="ic_ratio_method"):
        decompose(smooth(80, 7), 7, ic_ratio_method=value)


def test_warning_class():
    assert issubclass(SeasadjWarning, UserWarning)
    assert "SeasadjWarning" in seasadj.__all__
