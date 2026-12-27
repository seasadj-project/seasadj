"""Steps of the X-11 procedure: the 3x9 filter over few cycles, the parts B, C
and D as seen in the diagnostics and in the files o26 to o30, and the global
MSR where there is none."""

import math

import pytest

from seasadj import decompose, run
from seasadj.api import _weight_paths
from seasadj.ftn import alloc
from seasadj.wma import wm_ave

from conftest import _read_series, _write_i00, _write_series
from test_cli import synth

NEW_FILES = {"wIb": "o26_IBw.dat", "C1": "o27__C1.dat", "wIc": "o28_ICw.dat",
             "D1": "o29__D1.dat", "SI3": "o30_SI3.dat"}


# ------------------------------------------------- seasonal moving averages

def smooth(values, term, wm_term):
    """wm_ave of a 0-based list that starts at cycle position 1"""
    n = len(values)
    out, w = alloc(n), _weight_paths()
    assert wm_ave(n, term, 1, n, [0.0] + list(values), wm_term, out,
                  w["wm3"], w["wm5"], w["wm9"]) == n
    return out[1:]


@pytest.mark.parametrize("wm_term,fewest", [(3, 5), (5, 7), (9, 5)])
@pytest.mark.parametrize("term", [2, 5, 7])
def test_weights_add_up_to_1_for_any_number_of_cycles(wm_term, fewest, term):
    for cycles in range(fewest, 14):
        for extra in (0, 1):
            out = smooth([100.0] * (term * cycles + extra), term, wm_term)
            assert max(abs(v / 100.0 - 1.0) for v in out) <= 1e-12


@pytest.mark.parametrize("cycles", [5, 6, 7, 8, 9])
def test_3x9_over_9_cycles_or_fewer_uses_the_plain_mean(cycles):
    """The end weights of the e-th value from an end cover e + 5 values. Where
    the cycle position has fewer, its plain mean is used."""
    term = 2
    x = [10.0 + 3.0 * math.sin(1.3 * i) + 0.1 * i for i in range(term * cycles)]
    out = smooth(x, term, 9)
    for pos in range(term):
        column = x[pos::term]
        mean = 0.0
        for v in column:
            mean += v
        mean /= cycles
        for e in range(1, cycles + 1):
            is_mean = abs(out[pos + (e - 1) * term] - mean) <= 1e-12
            assert is_mean == (min(e, cycles + 1 - e) + 5 > cycles)


def test_final_3x9_over_8_cycles():
    """The whole decomposition with 3x9 chosen for 8 cycles (version 1 used
    weights that did not add up to 1 there)."""
    period, cycles = 12, 8
    data = [(100.0 + 0.1 * i)
            * (1.0 + 0.1 * math.sin(2 * math.pi * (i % period) / period))
            * (1.0 + 0.01 * math.sin(1.3 * i + 0.3)) for i in range(period * cycles)]
    r = decompose(data, period)
    assert r.diagnostics["swm_term"] == 9   # MSR 12.1, the limit is 6.5
    SI3, S2p = r.internals["SI3"], r.internals["S2p"]
    for pos in range(period):
        mean = 0.0
        for v in SI3[pos::period]:
            mean += v
        mean /= cycles
        for e in (4, 5):
            assert abs(S2p[pos + (e - 1) * period] / mean - 1.0) <= 1e-12
    for pa, t, s, irr in zip(r.prior_adjusted, r.trend, r.seasonal, r.irregular):
        assert abs(pa - t * s * irr) <= 1e-9 * (1 + abs(pa))


# ------------------------------------------- diagnostics and output files

@pytest.mark.parametrize("model,code", [("multiplicative", 0), ("additive", 1), ("log", 2)])
@pytest.mark.parametrize("n_forecast", [0, 7])
def test_new_outputs_and_diagnostics(tmp_path, capsys, model, code, n_forecast):
    series = synth(147, 7)
    n, data, forecast = 140 + n_forecast, series[:140], series[140:140 + n_forecast]
    r = decompose(data, 7, model=model, forecast=forecast or None)
    g, internals = r.diagnostics, r.internals

    assert len(g["h_terms_all"]) == len(g["sum_ratios_all"]) == 4
    assert g["h_terms"] == [g["h_terms_all"][0], g["h_terms_all"][3]]
    assert g["sum_ratios"] == [g["sum_ratios_all"][0], g["sum_ratios_all"][3]]
    assert all(len(internals[k]) == n for k in NEW_FILES)
    for (count, checked), k in zip(g["irregular_extremes"], ("wIb", "wIc")):
        assert checked == n
        assert count == len([w for w in internals[k] if w < 1.0])
        assert all(0.0 <= w <= 1.0 for w in internals[k])
    for k, w in (("C1", "wIb"), ("D1", "wIc")):
        kept = [(a, b) for a, b, c in zip(internals[k], r.prior_adjusted, internals[w]) if c == 1.0]
        assert kept and all(a == b for a, b in kept)

    (tmp_path / "in_data").mkdir()
    _write_i00(tmp_path / "in_data" / "i00_inp.dat", model=code, forecasting=int(n_forecast > 0))
    _write_series(tmp_path / "in_data" / "i01_org_ser.dat", data)
    if forecast:
        _write_series(tmp_path / "in_data" / "i02_fct_ser.dat", forecast)
    result = run(tmp_path)
    console = capsys.readouterr().out

    for k, name in NEW_FILES.items():
        assert _read_series(tmp_path / "out_data" / name) == internals[k]
    for k in ("h_terms", "h_terms_all", "sum_ratios", "sum_ratios_all",
              "irregular_extremes", "swm_term", "msr_ratio", "msr_count", "bias_sig"):
        assert result[k] == g[k]
    assert console == g["log"]
    assert [console.count(s) for s in ("h_term =", "SI replaced =", "I extremes =")] == [4, 2, 2]


def test_no_treatment_of_extremes():
    r = decompose(synth(140, 7), 7, replace_extreme=False)
    assert r.diagnostics["irregular_extremes"] == []
    assert set(r.internals["wIb"] + r.internals["wIc"]) == {1.0}
    assert r.internals["C1"] == r.internals["D1"] == r.prior_adjusted


# ------------------------------------------------------------- global MSR

def test_msr_is_nan_with_fewer_than_5_observed_cycles():
    """The MSR uses complete cycles of the observed period only."""
    data = synth(56, 7)
    r = decompose(data[:34], 7, forecast=data[34:])
    assert math.isnan(r.diagnostics["msr_ratio"])
    assert (r.diagnostics["swm_term"], r.diagnostics["msr_count"]) == (5, 0)
    assert "NaN" in r.diagnostics["log"]
    r = decompose(data[:35], 7, forecast=data[35:])
    assert math.isfinite(r.diagnostics["msr_ratio"])
