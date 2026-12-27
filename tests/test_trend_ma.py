"""trend_ma: decompose(), parameter N of i00_inp.dat and the CLI option."""

import csv
import re

import pytest

from seasadj import SeasadjError, decompose, run
from seasadj.__main__ import main

from conftest import _write_i00, _write_series
from test_cli import synth

# value of the argument -> code of parameter N
CODES = {None: 0, "9-13-23": 1, "5-7": 2, 5: 5, 7: 7, 9: 9, 13: 13, 23: 23}


def workdir(path, data, trend_ma=None, tail=None, term=7):
    (path / "in_data").mkdir(parents=True)
    i00 = path / "in_data" / "i00_inp.dat"
    _write_i00(i00, term=term, trend_ma=trend_ma)
    if tail is not None:
        with open(i00, "a", encoding="utf-8", newline="\n") as f:
            f.write("".join(line + "\n" for line in tail))
    _write_series(path / "in_data" / "i01_org_ser.dat", data)
    return path


@pytest.mark.parametrize("period", [4, 7, 12])
@pytest.mark.parametrize("trend_ma", list(CODES))
def test_all_values_work_in_both_modes(tmp_path, capsys, period, trend_ma):
    data = synth(period * 20, period)
    r = decompose(data, period, trend_ma=trend_ma)
    terms = r.diagnostics["h_terms_all"]
    assert len(terms) == 4 and r.diagnostics["h_terms"] == [terms[0], terms[3]]
    if isinstance(trend_ma, int):
        assert terms == [trend_ma] * 4
    elif trend_ma == "5-7" or (trend_ma is None and period == 4):
        assert terms[0] == 5 and set(terms) <= {5, 7}
    else:
        assert terms[0] in (9, 13) and set(terms) <= {9, 13, 23}
    for pa, t, s, irr in zip(r.prior_adjusted, r.trend, r.seasonal, r.irregular):
        assert abs(pa - t * s * irr) <= 1e-9 * (1 + abs(pa))

    result = run(workdir(tmp_path / "wd", data, CODES[trend_ma], term=period))
    assert result["params"]["trend_ma"] == CODES[trend_ma]
    assert result["h_terms_all"] == terms
    out = (tmp_path / "wd" / "out_data" / "o18_TC3.dat").read_text().split()
    assert [float(v) for v in out] == r.trend


@pytest.mark.parametrize("period,rule", [(4, "5-7"), (7, "9-13-23"), (12, "9-13-23")])
def test_default_is_the_rule_of_the_period(period, rule):
    data = synth(period * 20, period)
    a, b = decompose(data, period), decompose(data, period, trend_ma=rule)
    assert a.trend == b.trend and a.seasonal == b.seasonal
    assert a.diagnostics == b.diagnostics


def test_ratio_of_a_fixed_length_is_that_of_the_automatic_rule():
    """The first I/C ratio doesn't depend on the lengths chosen after it."""
    data = synth(140, 7)
    auto = decompose(data, 7).diagnostics["sum_ratios_all"]
    fixed = decompose(data, 7, trend_ma=5).diagnostics["sum_ratios_all"]
    assert auto[0] == fixed[0]


@pytest.mark.parametrize("bad", [0, 1, 2, 3, 11, 15, -5, True, False, 13.0, "13",
                                 "", "9-13", "auto", [13], (5, 7), float("nan")])
def test_other_values_are_refused(bad):
    with pytest.raises(SeasadjError, match="trend_ma must be .*" + re.escape(repr(bad))):
        decompose(synth(140, 7), 7, trend_ma=bad)


def test_integer_types_are_accepted():
    class Index:
        def __index__(self):
            return 13
    data = synth(140, 7)
    assert decompose(data, 7, trend_ma=Index()).trend == decompose(data, 7, trend_ma=13).trend


# ------------------------------------------------------- parameter N of i00

LINE = "-" * 60


@pytest.mark.parametrize("tail", [[], [LINE], ["", "", ""], [LINE, "", "", ""]],
                         ids=["nothing", "closing line", "blank lines", "line and blanks"])
def test_parameter_n_left_out_means_automatic(tmp_path, tail):
    result = run(workdir(tmp_path / "wd", synth(140, 7), tail=tail))
    assert result["params"]["trend_ma"] == 0


@pytest.mark.parametrize("tail", [
    [LINE, "N. trend_ma", "13"],
    [LINE, "N. trend_ma", "13", LINE],
    [LINE, "N. trend_ma", "13 terms"],
])
def test_parameter_n_given(tmp_path, tail):
    result = run(workdir(tmp_path / "wd", synth(140, 7), tail=tail))
    assert result["params"]["trend_ma"] == 13


@pytest.mark.parametrize("tail,message", [
    ([LINE, "N. trend_ma"], "cannot read parameter N"),
    ([LINE, "N. trend_ma", ""], "cannot read parameter N"),
    (["N. trend_ma", "13"], "cannot read parameter N"),
    ([LINE, "N. trend_ma", "9-13-23"], "cannot read parameter N"),
    ([LINE, "N. trend_ma", "13.0"], "cannot read parameter N"),
    ([LINE, "N. trend_ma", "3"], r"parameter N \(trend_ma\) must be"),
    ([LINE, "N. trend_ma", "11"], r"parameter N \(trend_ma\) must be"),
    ([LINE, "N. trend_ma", "-1"], r"parameter N \(trend_ma\) must be"),
])
def test_parameter_n_broken_or_out_of_range(tmp_path, tail, message):
    with pytest.raises(SeasadjError, match=message):
        run(workdir(tmp_path / "wd", synth(140, 7), tail=tail))


# ------------------------------------------------------------------- CLI

@pytest.fixture
def source(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("v\n" + "\n".join(repr(v) for v in synth(140, 7)) + "\n")
    return path


@pytest.mark.parametrize("trend_ma", list(CODES))
def test_cli_option(tmp_path, source, trend_ma):
    out = tmp_path / "o.csv"
    option = [] if trend_ma is None else ["--trend-ma", str(trend_ma)]
    assert main([str(source), "--period", "7", "-o", str(out), "--quiet", *option]) == 0
    with open(out, encoding="utf-8", newline="") as f:
        trend = [float(row["trend"]) for row in csv.DictReader(f)]
    assert trend == decompose(synth(140, 7), 7, trend_ma=trend_ma).trend


@pytest.mark.parametrize("bad", ["11", "13.0", "auto"])
def test_cli_refuses_other_values(source, bad):
    with pytest.raises(SystemExit) as e:
        main([str(source), "--period", "7", "--trend-ma", bad])
    assert e.value.code == 2


def test_cli_option_is_for_csv_input_only(tmp_path):
    wd = workdir(tmp_path / "wd", synth(140, 7))
    with pytest.raises(SystemExit) as e:
        main([str(wd), "--trend-ma", "13"])
    assert e.value.code == 2
