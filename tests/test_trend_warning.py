"""The warning about replaced trend values and the choice of the I/C ratio in
the file mode (parameter O of i00_inp.dat) and in the CSV mode."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

from seasadj import SeasadjError, SeasadjWarning, decompose, run
from seasadj.__main__ import main
from seasadj.out import trend_warning

from conftest import _read_series, _write_i00, _write_series
from test_cli import synth
from test_nonpositive_trend import peak, step

LINE = "-" * 60
FIRST = ("WARNING: The estimated trend was zero or negative at some points."
         " These values were replaced using the nearest positive values, and"
         " the calculation continued.")
LAST = ("WARNING: Results around these points need caution. Check the data for"
        " outliers and level shifts")


def workdir(path, data, forecast=None, tail=(), **params):
    (path / "in_data").mkdir(parents=True)
    i00 = path / "in_data" / "i00_inp.dat"
    _write_i00(i00, forecasting=int(forecast is not None), **params)
    with open(i00, "a", encoding="utf-8", newline="\n") as f:
        f.write("".join(line + "\n" for line in tail))
    _write_series(path / "in_data" / "i01_org_ser.dat", data)
    if forecast is not None:
        _write_series(path / "in_data" / "i02_fct_ser.dat", forecast)
    return path


def warned(*args, **kwargs):
    """decompose() of a series whose trend is corrected."""
    with pytest.warns(SeasadjWarning):
        return decompose(*args, **kwargs)


def table_lines(text):
    """[(kind, table, count, positions as written)] of the warning lines."""
    return [(k, t, int(c), p) for (k, t, c, p) in re.findall(
        r"warning:   (\w+) trend \((\w+)\): count = (\d+), position = (.*)$",
        text, flags=re.I | re.M)]


def expected_lines(fixed):
    out = []
    for table, idx in fixed:
        pos = ", ".join(str(i + 1) for i in idx[:10])
        out.append(("Final" if table == "D12" else "Intermediate", table,
                    len(idx), pos + (", ..." if len(idx) > 10 else "")))
    return out


# ------------------------------------------------------------ text of the lines

def test_lines_of_the_warning():
    assert trend_warning([], True) == []
    lines = trend_warning([("D7", [7]), ("D12", list(range(7, 21)))], True)
    assert ["WARNING: " + s for s in lines] == [
        FIRST,
        "WARNING:   Intermediate trend (D7): count = 1, position = 7",
        "WARNING:   Final trend (D12): count = 14, position ="
        " 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, ...",
        LAST + ", and the forecast if there is one."]


def test_labels_are_added_to_the_positions():
    lines = trend_warning([("D12", [1, 2, 3])], False, ["Jan", "", "Mar"])
    assert lines[1].endswith("position = 1 (Jan), 2, 3 (Mar)")
    assert "forecast" not in lines[2]


# -------------------------------------------------------------------- file mode

@pytest.mark.parametrize("ic_method, name", [(None, "absolute"), (0, "absolute"),
                                             (1, "x13")])
@pytest.mark.parametrize("model", ["multiplicative", "log"])
@pytest.mark.parametrize("with_forecast", [False, True])
def test_file_mode(tmp_path, capsys, with_forecast, model, ic_method, name):
    data = step() if model == "multiplicative" else peak(120, 12, 40)
    cut = len(data) - (12 if with_forecast else 0)
    forecast = data[cut:] if with_forecast else None
    r = warned(data[:cut], 12, model=model, forecast=forecast,
               ic_ratio_method=name)
    fixed = r.diagnostics["trend_fixed"]

    wd = workdir(tmp_path / "wd", data[:cut], forecast, term=12,
                 model=0 if model == "multiplicative" else 2, ic_method=ic_method)
    capsys.readouterr()
    result = run(wd)
    captured = capsys.readouterr()

    assert result["params"]["ic_method"] == (ic_method or 0)
    assert result["trend_fixed"] == [(t, [i + 1 for i in idx]) for t, idx in fixed]
    assert _read_series(wd / "out_data" / "o18_TC3.dat") == r.trend
    assert _read_series(wd / "out_data" / "o17__A2.dat") == r.adjusted
    assert captured.err == ""
    lines = [s for s in captured.out.splitlines() if s.startswith("WARNING:")]
    assert lines[0] == FIRST
    assert lines[-1] == LAST + ", and the forecast if there is one."
    assert table_lines("\n".join(lines)) == expected_lines(fixed)
    assert len(lines) == len(fixed) + 2

    # the setting is written for the method of X-13ARIMA-SEATS only
    text = (wd / "out_data" / "o21_INT.dat").read_text()
    assert ("ic_method" in text) == (ic_method == 1)


def test_file_mode_without_correction_is_silent(tmp_path, capsys):
    result = run(workdir(tmp_path / "wd", synth(140, 7)))
    assert result["trend_fixed"] == []
    assert "WARNING" not in capsys.readouterr().out


N = [LINE, "N. trend_ma", "13"]


@pytest.mark.parametrize("tail", [[], [LINE], ["", "", ""], [LINE, "", "", ""]],
                         ids=["nothing", "closing line", "blank lines", "line and blanks"])
def test_parameter_o_left_out_means_standard(tmp_path, tail):
    params = run(workdir(tmp_path / "wd", synth(140, 7), tail=N + tail))["params"]
    assert (params["trend_ma"], params["ic_method"]) == (13, 0)


@pytest.mark.parametrize("tail", [
    [LINE, "O. ic_method", "1"],
    [LINE, "O. ic_method", "1", LINE],
    [LINE, "O. ic_method", "1 (X-13)", LINE, "a note"],
])
def test_parameter_o_given(tmp_path, tail):
    params = run(workdir(tmp_path / "wd", synth(140, 7), tail=N + tail))["params"]
    assert (params["trend_ma"], params["ic_method"]) == (13, 1)


@pytest.mark.parametrize("tail, message", [
    ([LINE, "O. ic_method"], r"cannot read parameter O \(ic_method\) .*after block N"),
    ([LINE, "O. ic_method", ""], "cannot read parameter O"),
    (["O. ic_method", "1"], "cannot read parameter O"),
    ([LINE, "O. ic_method", "x13"], "cannot read parameter O"),
    ([LINE, "O. ic_method", "1.0"], "cannot read parameter O"),
    ([LINE, "O. ic_method", "2"], r"parameter O \(ic_method\) must be 0"),
    ([LINE, "O. ic_method", "-1"], r"parameter O \(ic_method\) must be 0"),
])
def test_parameter_o_broken_or_out_of_range(tmp_path, tail, message):
    with pytest.raises(SeasadjError, match=message):
        run(workdir(tmp_path / "wd", synth(140, 7), tail=N + tail))


# --------------------------------------------------------------------- CSV mode

def write_csv(path, data, dates=True):
    rows = [f"d{i},{v!r}" if dates else repr(v) for i, v in enumerate(data, 1)]
    path.write_text("\n".join(["date,v" if dates else "v"] + rows) + "\n")
    return path


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize("dates", [False, True])
@pytest.mark.parametrize("method", [None, "absolute", "x13"])
def test_csv_mode(tmp_path, capsys, recwarn, method, dates, quiet):
    source = write_csv(tmp_path / "a.csv", step(), dates)
    option = [] if method is None else ["--ic-ratio-method", method]
    assert main([str(source), "--period", "12", "-o", str(tmp_path / "o.csv"),
                 *option, *(["--quiet"] if quiet else [])]) == 0
    captured = capsys.readouterr()
    assert len(recwarn) == 0            # not in the form of the warnings module

    r = warned(step(), 12, ic_ratio_method=method or "absolute")
    fixed = r.diagnostics["trend_fixed"]
    lines = [s for s in captured.err.splitlines()
             if s.startswith("seasadj: warning: ")]
    assert lines[0] == FIRST.replace("WARNING", "seasadj: warning")
    assert lines[-1] == LAST.replace("WARNING", "seasadj: warning") + "."
    expected = expected_lines(fixed)
    if dates:
        expected = [(k, t, c, re.sub(r"(\d+)", r"\1 (d\1)", p))
                    for (k, t, c, p) in expected]
    assert table_lines("\n".join(lines)) == expected
    assert len(lines) == len(fixed) + 2
    if quiet:
        assert captured.err.splitlines() == lines
    assert captured.out == ""

    rows = (tmp_path / "o.csv").read_text().splitlines()[1:]
    assert [float(s.split(",")[int(dates) + 2]) for s in rows] == r.trend


def test_csv_warning_does_not_depend_on_the_warning_filters(tmp_path):
    source = write_csv(tmp_path / "a.csv", step())
    src = str(Path(__file__).resolve().parents[1] / "src")
    for flag in ("ignore", "error"):
        p = subprocess.run(
            [sys.executable, "-W", flag, "-c",
             f"import sys; sys.path.insert(0, {src!r});"
             " from seasadj.__main__ import main; sys.exit(main(sys.argv[1:]))",
             str(source), "--period", "12", "-o", "-", "--quiet"],
            capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        assert p.stderr.startswith("seasadj: warning: The estimated trend")
        assert "warning" not in p.stdout


def test_csv_mode_without_correction_is_silent(tmp_path, capsys):
    source = write_csv(tmp_path / "a.csv", synth(140, 7))
    assert main([str(source), "--period", "7", "-o", str(tmp_path / "o.csv"),
                 "--quiet"]) == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


def test_csv_option_refuses_other_values_and_directories(tmp_path):
    source = write_csv(tmp_path / "a.csv", step())
    wd = workdir(tmp_path / "wd", synth(140, 7))
    for args in ([str(source), "--period", "12", "--ic-ratio-method", "1"],
                 [str(wd), "--ic-ratio-method", "x13"]):
        with pytest.raises(SystemExit) as e:
            main(args)
        assert e.value.code == 2
