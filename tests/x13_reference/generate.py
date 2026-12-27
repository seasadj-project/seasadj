#!/usr/bin/env python3
"""Generate the inputs (in.dat) and spec files of the X-13 reference cases.

The series are built by the functions of ../golden_public/generate.py, with
the four floating-point operations only, so every IEEE 754 platform writes the
same bytes.

    python tests/x13_reference/generate.py          # (re)write inputs and specs
    python tests/x13_reference/generate.py --check  # compare, write nothing
"""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location(
    "golden_public_generate", HERE.parent / "golden_public" / "generate.py")
_golden = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_golden)

MODELS = {"multiplicative": 0, "additive": 1, "log": 2}
MODES = {"multiplicative": "mult", "additive": "add", "log": "logadd"}
START_YEAR = 2001
TABLES = ("b17", "c17", "d10", "d11", "d12", "d13")

SEASON = [-0.10, -0.07, 0.02, 0.00, 0.01, 0.03,
          0.02, -0.02, -0.01, 0.02, 0.01, 0.09]
SEASON_END = [-0.06, -0.09, 0.05, 0.02, -0.01, 0.01,
              0.05, -0.05, -0.02, 0.02, 0.01, 0.07]

# first: position in the year of the first observation; n_fct: forecasts made
# by X-13. The other parameters are explained in ../golden_public/generate.py.
# In X7 to X10 trend values that are not positive are replaced: trend_ma is a
# fixed Henderson length, ic_ratio "x13" the formula decompose() has to use, and
# values a series that is given instead of generated.
CASES = {
    "X1_period12_multiplicative": dict(
        term=12, model="multiplicative", first=7, n_obs=150, n_fct=12,
        seed=21013, level=140.0, slope=0.2, swing=24.0, swing_len=50,
        season_a=SEASON, season_b=SEASON_END,
        noise=0.019, echo=0.2, spikes=[(40, 0.12), (97, -0.10)]),
    "X2_period12_additive": dict(
        term=12, model="additive", first=1, n_obs=180, n_fct=0,
        seed=22008, level=400.0, slope=0.3, swing=20.0, swing_len=96,
        season_a=[200 * v for v in SEASON],
        season_b=[200 * v for v in SEASON_END],
        noise=8.0, spikes=[(66, 50.0)]),
    "X3_period12_log": dict(
        term=12, model="log", first=1, n_obs=144, n_fct=12,
        seed=23001, level=250.0, slope=0.8, swing=70.0, swing_len=48,
        season_a=SEASON, season_b=SEASON[4:] + SEASON[:4],
        noise=0.006, spikes=[(75, 0.08)]),
    "X4_period12_short_3x9": dict(
        term=12, model="multiplicative", first=1, n_obs=106, n_fct=0,
        seed=24001, level=180.0, slope=0.2, swing=22.0, swing_len=52,
        season_a=SEASON, season_b=SEASON,
        noise=0.014, echo=0.6, spikes=[]),
    "X5_period4_multiplicative": dict(
        term=4, model="multiplicative", first=3, n_obs=78, n_fct=0,
        seed=25027, level=220.0, slope=0.6, swing=12.0, swing_len=30,
        season_a=[0.05, -0.08, -0.02, 0.05],
        season_b=[0.03, -0.05, -0.04, 0.06],
        noise=0.028, spikes=[]),
    "X6_period4_additive": dict(
        term=4, model="additive", first=1, n_obs=88, n_fct=0,
        seed=26001, level=300.0, slope=1.0, swing=60.0, swing_len=28,
        season_a=[12.0, -18.0, -4.0, 10.0],
        season_b=[-6.0, -4.0, 14.0, -4.0],
        noise=2.0, spikes=[(37, 20.0)]),
    "X7_period12_replaced_trend": dict(
        term=12, model="multiplicative", first=4, n_obs=120, n_fct=12,
        trend_ma=13, ic_ratio="x13",
        seed=27007, level=50.0, slope=0.1, swing=2.0, swing_len=48,
        season_a=SEASON, season_b=SEASON,
        noise=0.03, spikes=[(t, 24.0) for t in range(119, 121)]),
    "X8_period12_log_replaced_trend": dict(
        term=12, model="log", first=2, n_obs=119, n_fct=12,
        seed=28002, level=50.0, slope=0.1, swing=2.0, swing_len=48,
        season_a=[0.0] * 11 + [29.0], season_b=[0.0] * 11 + [29.0],
        noise=0.03, spikes=[]),
    "X9_period4_replaced_trend": dict(
        term=4, model="multiplicative", first=1, n_obs=32, n_fct=0,
        ic_ratio="x13",
        values=[3, 5, 1, 20, 2, 1, 1, 1, 5, 20, 2, 10, 1, 2, 1, 2,
                10, 3, 1, 10, 1, 1, 1, 20, 1, 1, 1, 1, 2, 2, 1, 1]),
    "X10_period4_log_replaced_trend": dict(
        term=4, model="log", first=1, n_obs=61, n_fct=4,
        seed=29001, level=50.0, slope=0.1, swing=2.0, swing_len=16,
        season_a=[19.0, 0.0, 0.0, 0.0], season_b=[19.0, 0.0, 0.0, 0.0],
        noise=0.03, spikes=[]),
}


def key(case):
    """X1, X2, ... : the name X-13 gives its files."""
    return case.split("_")[0]


def spec_file(case):
    """The X-13 spec of one case."""
    c = CASES[case]
    out = (f'series{{ title="{key(case)}" start={START_YEAR}.{c["first"]}'
           f' period={c["term"]} file="in.dat" format="free" }}\n')
    if c["n_fct"]:
        if c["model"] != "additive":
            out += "transform{ function=log }\n"
        out += ("arima{ model=(0 1 1)(0 1 1) }\n"
                f"forecast{{ maxlead={c['n_fct']} save=fct }}\n")
    trend_ma = f" trendma={c['trend_ma']}" if "trend_ma" in c else ""
    out += (f"x11{{ mode={MODES[c['model']]} seasonalma=msr{trend_ma}"
            " sigmalim=(1.5 2.5)\n  print=(b7 c7 d7 autosf)\n"
            f"  save=({' '.join(TABLES)}) }}\n")
    return out


def input_files(case):
    """{file name: bytes} of the files X-13 reads."""
    c = CASES[case]
    if "values" in c:
        values = c["values"]
    else:
        values = _golden.series(
            dict(c, model=MODELS[c["model"]], n_fct=0))["i01_org_ser.dat"]
    data = "".join("%.10f\n" % v for v in values)
    return {"in.dat": data.encode("ascii"),
            key(case) + ".spc": spec_file(case).encode("ascii")}


def differences():
    """Paths of the committed files that differ from what is generated."""
    bad = []
    for case in CASES:
        for name, data in input_files(case).items():
            path = HERE / case / name
            if not path.is_file() or path.read_bytes() != data:
                bad.append(f"{case}/{name}")
    return bad


def main(argv):
    if argv == ["--check"]:
        bad = differences()
        for path in bad:
            print("differs:", path)
        print("inputs differ" if bad else "inputs match the generator")
        return 1 if bad else 0
    if argv:
        print("usage: generate.py [--check]")
        return 2
    for case in CASES:
        (HERE / case).mkdir(exist_ok=True)
        for name, data in input_files(case).items():
            (HERE / case / name).write_bytes(data)
        print("wrote", case)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
