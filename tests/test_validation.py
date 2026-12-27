"""Input validation and error reporting (v1.1.2).

Contract: invalid input -> SeasadjError, never a bare ZeroDivisionError /
TypeError, never a Traceback.
  decompose()  : nothing on standard output, whatever `verbose` is
  CSV mode     : one "seasadj: error: ..." line on standard error
  file mode    : one "ERROR: ..." line on standard output (Fortran-compatible)
All data are synthetic.
"""

import math

import pytest

from seasadj import SeasadjError, decompose
from seasadj.__main__ import main

from test_cli import make_workdir, synth


def good(n=140, period=7):
    return synth(n, period)


# ---------------------------------------------------------------- M4: NaN/inf

@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("model", ["multiplicative", "additive", "log"])
def test_nonfinite_data_is_rejected(bad, model):
    data = good()
    data[3] = bad
    with pytest.raises(SeasadjError, match=r"data contains a missing value.*index 3"):
        decompose(data, 7, model=model)


@pytest.mark.parametrize("name", ["forecast", "holiday_effect",
                                  "holiday_regressor", "ao_effect", "ls_effect"])
def test_nonfinite_in_every_series_argument(name):
    n, f = 140, 14
    kwargs = dict(forecast=good(f), holiday_effect=[1.0] * (n + f),
                  holiday_regressor=[0.0] * (n + f),
                  ao_effect=[1.0] * (n + f), ls_effect=[1.0] * (n + f))
    kwargs[name] = list(kwargs[name])
    kwargs[name][0] = float("nan")
    with pytest.raises(SeasadjError, match=f"{name} contains a missing value.*index 0"):
        decompose(good(n), 7, **kwargs)


@pytest.mark.parametrize("kwargs", [
    {"holiday_coef": float("nan")},
    {"sigma": (float("nan"), 2.5)},
    {"sigma": (1.5, float("inf"))},
])
def test_nonfinite_scalars_are_rejected(kwargs):
    with pytest.raises(SeasadjError, match="finite"):
        decompose(good(), 7, **kwargs)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_file_mode_rejects_nonfinite_like_the_api(tmp_path, capsys, bad):
    data = good()
    data[3] = bad
    wd = make_workdir(tmp_path / "wd", data)
    assert main([str(wd)]) == 1
    out = capsys.readouterr().out
    assert out.count("ERROR:") == 1
    assert "i01_org_ser.dat" in out and "value #4" in out
    assert "Traceback" not in out


# ----------------------------------------------------------- M3: no variation

@pytest.mark.parametrize("model", ["multiplicative", "additive", "log"])
@pytest.mark.parametrize("period", [2, 4, 5, 7, 12])
@pytest.mark.parametrize("value", [0.1, 1.0, 100.0, 12345.678])
def test_constant_series_raises_no_variation_or_completes(model, period, value):
    """A constant series has no trend to measure, and is refused where the
    trend filter would need a division by 0. For some values and periods the
    estimated trend moves in its last digit, because the weights of a filter
    add up to 1 within rounding only, and the run completes. Both are right ;
    any other exception, a NaN or an infinity is not."""
    try:
        r = decompose([value] * 400, period, model=model)
    except SeasadjError as e:
        assert "no variation" in str(e)
        return
    neutral = 0.0 if model == "additive" else 1.0
    assert all(abs(v - value) <= 1e-9 * value for v in r.trend + r.adjusted)
    scale = value if model == "additive" else 1.0
    assert all(abs(v - neutral) <= 1e-9 * scale for v in r.seasonal + r.irregular)


@pytest.mark.parametrize("model", ["additive", "log"])
def test_constant_series_cases_that_raised_now_say_no_variation(model):
    with pytest.raises(SeasadjError, match="no variation"):
        decompose([100.0] * 400, 7, model=model)


def test_all_zero_additive_series():
    with pytest.raises(SeasadjError, match="no variation"):
        decompose([0.0] * 400, 7, model="additive")


# ------------------------------------------------------------ L7 / L8: types

def test_period_accepts_numpy_integers_with_identical_result():
    np = pytest.importorskip("numpy")
    data = good()
    a = decompose(data, 7)
    b = decompose(data, np.int64(7), first_position=np.int64(1),
                  ft_o=np.int32(1), seasonal_ma=np.int64(3))
    assert a.trend == b.trend and a.seasonal == b.seasonal
    assert a.irregular == b.irregular and a.adjusted == b.adjusted
    assert isinstance(b.period, int) and b.period == 7


@pytest.mark.parametrize("name,value,fragment", [
    ("period", 7.0, "period must be an integer (got float)"),
    ("period", True, "period must be an integer (got bool)"),
    ("period", "7", "period must be an integer (got str)"),
    ("period", 1, "period must be 2 or larger (got 1)"),
    ("first_position", 1.0, "first_position must be an integer (got float)"),
    ("ft_o", 1.0, "ft_o must be an integer (got float)"),
    ("seasonal_ma", 3.0, "seasonal_ma must be an integer (got float)"),
    ("seasonal_ma", 4, "seasonal_ma must be 3, 5 or 9 (got 4)"),
])
def test_argument_type_and_value_errors_are_distinct(name, value, fragment):
    kwargs = {name: value}
    period = kwargs.pop("period", 7)
    with pytest.raises(SeasadjError, match=fragment.replace("(", r"\(").replace(")", r"\)")):
        decompose(good(), period, **kwargs)


@pytest.mark.parametrize("sigma", [1.5, None, (1.5,), (1.0, 2.0, 3.0), "ab"])
def test_sigma_must_be_a_pair(sigma):
    with pytest.raises(SeasadjError, match="sigma"):
        decompose(good(), 7, sigma=sigma)


# --------------------------------------------- no stdout from decompose()

@pytest.mark.parametrize("verbose", [False, True])
@pytest.mark.parametrize("make", [
    lambda: dict(data=[1.0] * 8000, period=24),               # too long
    lambda: dict(data=[1.0] * 10, period=7),                  # too short
    lambda: dict(data=[float("nan")] * 140, period=7),        # NaN
    lambda: dict(data=[-1.0] * 140, period=7),                # not positive
])
def test_decompose_writes_nothing_to_stdout_on_error(capsys, verbose, make):
    with pytest.raises(SeasadjError):
        decompose(verbose=verbose, **make())
    cap = capsys.readouterr()
    assert cap.out == ""


def test_decompose_error_inside_the_pipeline_never_prints_ERROR(capsys):
    # verbose=False captures the progress lines; verbose=True prints them (as
    # requested) but the error itself is only the exception, never "ERROR: ..."
    with pytest.raises(SeasadjError, match="no variation"):
        decompose([100.0] * 400, 7, model="additive")
    assert capsys.readouterr().out == ""
    with pytest.raises(SeasadjError, match="no variation"):
        decompose([100.0] * 400, 7, model="additive", verbose=True)
    assert "ERROR" not in capsys.readouterr().out


# ------------------------------------------------------- CSV mode messages

def _csv(path, header, rows):
    text = (header + "\n" if header else "") + "\n".join(rows) + "\n"
    path.write_text(text, encoding="utf-8")
    return path


def test_csv_empty_cell_names_the_column_and_says_missing(tmp_path, capsys):
    rows = [f"2020-01-{i % 28 + 1:02d},{v!r}" for i, v in enumerate(good())]
    rows[9] = "2020-01-10,"
    src = _csv(tmp_path / "a.csv", "date,Demand", rows)
    assert main([str(src), "--period", "7"]) == 1
    cap = capsys.readouterr()
    assert cap.out == ""
    lines = [l for l in cap.err.splitlines() if l.strip()]
    assert len(lines) == 1 and lines[0].startswith("seasadj: error:")
    assert 'row 11' in lines[0] and '"Demand"' in lines[0]
    assert "empty cell" in lines[0] and "missing" in lines[0]


def test_csv_non_numeric_cell_names_the_column(tmp_path, capsys):
    rows = [repr(v) for v in good()]
    rows[4] = "n/a"
    src = _csv(tmp_path / "a.csv", "Demand", rows)
    assert main([str(src), "--period", "7"]) == 1
    cap = capsys.readouterr()
    assert "row 6" in cap.err and "'n/a'" in cap.err and '"Demand"' in cap.err


def test_csv_without_header_uses_the_column_number(tmp_path, capsys):
    rows = [f"d{i},{v!r}" for i, v in enumerate(good())]
    rows[4] = "d4,"
    src = _csv(tmp_path / "a.csv", None, rows)
    assert main([str(src), "--period", "7", "--no-header"]) == 1
    err = capsys.readouterr().err
    assert "row 5" in err and "column 1" in err and "empty cell" in err


def test_csv_decompose_error_is_reported_once_on_stderr_only(tmp_path, capsys):
    src = _csv(tmp_path / "a.csv", "Demand", ["100.0"] * 400)
    assert main([str(src), "--period", "7", "--model", "additive", "-o", "-"]) == 1
    cap = capsys.readouterr()
    assert cap.out == ""
    assert cap.err.count("error:") == 1 and "no variation" in cap.err
    assert "ERROR:" not in cap.err
    assert "Traceback" not in cap.err


def test_csv_too_many_observations_message_is_actionable(tmp_path, capsys):
    src = _csv(tmp_path / "a.csv", "Demand", ["1.0"] * 8000)
    assert main([str(src), "--period", "24"]) == 1
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "too many observations" in cap.err and "8000 given" in cap.err
    assert "7300" in cap.err and "compile" not in cap.err
    assert "max_t" not in cap.err


# ----------------------------------------------------------- file mode

def test_file_mode_prints_error_exactly_once_on_stdout(tmp_path, capsys):
    wd = make_workdir(tmp_path / "wd", [1.0] * 8000)
    assert main([str(wd)]) == 1
    cap = capsys.readouterr()
    assert cap.out.count("ERROR:") == 1
    assert cap.out.rstrip().splitlines()[-1].startswith("ERROR:")
    assert "too many observations" in cap.out
    assert "Traceback" not in cap.out + cap.err
    assert "ERROR" not in cap.err


def test_file_mode_error_in_the_pipeline_is_also_reported_once(tmp_path, capsys):
    # constant series, multiplicative, period 7 (the default of make_workdir)
    wd = make_workdir(tmp_path / "wd", [100.0] * 400)
    assert main([str(wd)]) == 1
    cap = capsys.readouterr()
    assert cap.out.count("ERROR:") == 1 and "no variation" in cap.out
    assert cap.out.rstrip().splitlines()[-1].startswith("ERROR:")
    assert "Traceback" not in cap.out + cap.err
