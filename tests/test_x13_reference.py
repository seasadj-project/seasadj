"""Compare decompose() with tables saved by X-13ARIMA-SEATS for ten monthly
and quarterly series (tests/x13_reference/). In X7 to X10 trend values that are
not positive are replaced.

Pass criteria, the same on every platform:
  - D10 to D13 : relative difference <= 1e-10. The additive model divides by
    the mean of the observations, because its seasonal and irregular are
    close to zero
  - weights B17 and C17 : absolute difference <= 1e-10
  - Henderson terms, seasonal moving average, number of MSR passes : equal
  - I/C ratios and the last MSR : equal to the two decimals X-13 prints
  - trends with replaced values : the same as in the warnings of X-13

    python -m pytest tests/test_x13_reference.py -v
    python tests/test_x13_reference.py        # largest difference per table
"""

import importlib.util
import json
import sys
import warnings
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
DATA_DIR = TESTS_DIR / "x13_reference"
if __name__ == "__main__":  # under pytest, conftest.py does this
    sys.path.insert(0, str(TESTS_DIR.parent / "src"))

from seasadj import SeasadjWarning, decompose  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "x13_reference_generate", DATA_DIR / "generate.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

TOL = 1e-10
PRINTED = 0.005 + 1e-6  # half a unit of the second decimal
WEIGHTS = {"b17": "wIb", "c17": "wIc"}
FINAL = {"d10": "seasonal", "d11": "adjusted", "d12": "trend",
         "d13": "irregular"}


def read_table(case, ext):
    """[(YYYYpp, value)] of a table saved by X-13."""
    path = DATA_DIR / case / f"{gen.key(case)}.{ext}"
    rows = [s.split() for s in path.read_text("ascii").splitlines()[2:]]
    return [(int(r[0]), float(r[1])) for r in rows]


def periods(case, start, n):
    """YYYYpp of n periods, the first one start periods after the first
    observation."""
    c = gen.CASES[case]
    k0 = c["first"] - 1 + start
    return [(gen.START_YEAR + k // c["term"]) * 100 + k % c["term"] + 1
            for k in range(k0, k0 + n)]


def run_case(case):
    c = gen.CASES[case]
    text = (DATA_DIR / case / "in.dat").read_text("ascii")
    obs = [float(v) for v in text.split()]
    assert len(obs) == c["n_obs"]
    forecast = None
    if c["n_fct"]:
        table = read_table(case, "fct")
        assert [d for d, _ in table] == periods(case, c["n_obs"], c["n_fct"])
        forecast = [v for _, v in table]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SeasadjWarning)  # see test_choices
        return obs, decompose(obs, c["term"], first_position=c["first"],
                              model=c["model"], forecast=forecast,
                              trend_ma=c.get("trend_ma"),
                              ic_ratio_method=c.get("ic_ratio", "absolute"))


def differences(case, obs, result):
    """{table: [difference of each observed period]}"""
    level = sum(obs) / len(obs)
    out = {}
    for ext in gen.TABLES:
        table = read_table(case, ext)
        assert [d for d, _ in table] == periods(case, 0, len(obs)), ext
        got = (result.internals[WEIGHTS[ext]] if ext in WEIGHTS
               else getattr(result, FINAL[ext]))
        # seasadj also returns the forecast periods, X-13 does not save them
        assert len(got) == len(obs) + gen.CASES[case]["n_fct"], ext
        dif = [abs(g - v) for g, (_, v) in zip(got, table)]
        if ext not in WEIGHTS:
            dif = [d / (level if gen.CASES[case]["model"] == "additive"
                        else abs(v)) for d, (_, v) in zip(dif, table)]
        out[ext] = dif
    return out


@pytest.fixture(scope="module", params=list(gen.CASES))
def case_run(request):
    return (request.param, *run_case(request.param))


def test_tables(case_run):
    bad = {ext: (sum(not d <= TOL for d in dif), max(dif))
           for ext, dif in differences(*case_run).items()
           if not all(d <= TOL for d in dif)}
    assert not bad, f"(values over {TOL}, largest difference): {bad}"


def test_choices(case_run):
    case, _, result = case_run
    x13 = json.loads((DATA_DIR / case / "choices.json").read_text("ascii"))
    d = result.diagnostics
    assert d["h_terms_all"] == x13["henderson_terms"]
    assert [d["swm_term"]] == x13["seasonal_ma"]
    # for period 4 X-13 prints the I/C ratio before it is tripled
    scale = 3 if gen.CASES[case]["term"] == 4 else 1
    assert len(d["sum_ratios_all"]) == len(x13["ic_ratios"])
    for got, want in zip(d["sum_ratios_all"], x13["ic_ratios"]):
        assert abs(got / scale - want) <= PRINTED
    assert ([table for table, _ in d["trend_fixed"]]
            == x13.get("replaced_trends", []))
    # none of these cases runs out of cycles: the last pass decides
    assert d["msr_count"] == len(x13["msr"]) - 1
    assert abs(d["msr_ratio"] - x13["msr"][-1]) <= PRINTED


def test_inputs_match_generator():
    assert gen.differences() == []


if __name__ == "__main__":
    for name in gen.CASES:
        dif = differences(name, *run_case(name))
        print(name, " ".join(f"{t} {max(v):.1e}" for t, v in dif.items()),
              "over", sum(not d <= TOL for v in dif.values() for d in v))
