#!/usr/bin/env python3
"""Generate the inputs of the eight public golden cases.

Only integer arithmetic and the four floating-point operations are used (no
math, random or numpy), so every IEEE 754 platform writes the same bytes.

    python tests/golden_public/generate.py          # (re)write all inputs
    python tests/golden_public/generate.py --check  # compare, write nothing
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Series parameters. Positions t are 1-based.
#   level, slope       linear part of the trend-cycle
#   swing, swing_len   height and length of the smooth periodic swing
#   season_a, season_b seasonal pattern at the start and at the end of the
#                      series (mixed linearly in between); relative deviations
#                      for the multiplicative and log models, amounts for the
#                      additive model
#   noise              scale of the irregular (same convention)
#   echo               optional: this fraction of the irregular one cycle
#                      earlier is subtracted, so that the irregular tends to
#                      flip from cycle to cycle (a steadier seasonal pattern);
#                      a negative value adds it (a more changeable pattern)
#   trend_ma           optional: value of block N (left out otherwise)
#   spikes             unmodelled outliers: (t, size)
#   holiday            (step, phase, coefficient) of the holiday indicator
#   ao, ls             (t, size) of the modelled additive outlier / level shift
CASES = {
    "P1_period7_multiplicative": dict(
        term=7, model=0, rep_si=1, iwm=3, first=3, n_obs=728, n_fct=21,
        seed=1001, level=120.0, slope=0.04, swing=14.0, swing_len=260,
        season_a=[0.12, 0.05, 0.01, -0.02, 0.03, -0.11, -0.08],
        season_b=[0.09, 0.07, 0.00, -0.01, 0.05, -0.12, -0.08],
        noise=0.030, echo=-0.4,
        spikes=[(101, 0.22), (333, -0.18), (590, 0.25)],
        holiday=(33, 11, 0.07), ao=(205, 0.20), ls=(455, 0.15)),
    "P2_period7_log": dict(
        term=7, model=2, rep_si=1, iwm=5, first=1, n_obs=728, n_fct=14,
        seed=2002, level=300.0, slope=0.10, swing=180.0, swing_len=110,
        season_a=[0.15, 0.04, -0.03, -0.05, 0.02, -0.06, -0.07],
        season_b=[0.14, 0.05, -0.03, -0.05, 0.02, -0.06, -0.07],
        noise=0.030, echo=0.7,
        spikes=[(88, -0.20), (401, 0.24)],
        holiday=(45, 17, 0.065), ao=(264, -0.16), ls=(512, -0.12)),
    "P3_period12_multiplicative": dict(
        term=12, model=0, rep_si=0, iwm=3, first=1, n_obs=240, n_fct=0,
        seed=3003, level=90.0, slope=0.15, swing=21.6, swing_len=60,
        season_a=[-0.10, -0.07, 0.02, 0.00, 0.01, 0.03,
                  0.02, -0.02, -0.01, 0.02, 0.01, 0.09],
        season_b=[-0.04, -0.09, 0.05, 0.03, -0.02, 0.00,
                  0.06, -0.05, -0.02, 0.01, 0.00, 0.07],
        noise=0.0044,
        spikes=[]),
    "P4_period12_additive": dict(
        term=12, model=1, rep_si=1, iwm=3, first=4, n_obs=192, n_fct=12,
        seed=4158, level=500.0, slope=0.60, swing=40.0, swing_len=72,
        season_a=[-24.0, -18.0, 6.0, 2.0, 4.0, 8.0,
                  10.0, -6.0, -2.0, 4.0, 2.0, 14.0],
        season_b=[-12.0, -24.0, 15.0, 8.0, -5.0, 2.0,
                  19.0, -15.0, -5.0, 1.0, 5.0, 11.0],
        noise=2.4,
        spikes=[(41, 45.0), (137, -38.0)],
        holiday=(31, 9, 9.0), ao=(77, 40.0), ls=(121, 25.0)),
    "P5_period24_log": dict(
        term=24, model=2, rep_si=1, iwm=3, first=1, n_obs=1008, n_fct=0,
        seed=5005, level=80.0, slope=0.01, swing=6.0, swing_len=336,
        season_a=[-0.30, -0.36, -0.40, -0.41, -0.38, -0.28,
                  -0.10, 0.12, 0.25, 0.27, 0.24, 0.22,
                  0.20, 0.19, 0.18, 0.19, 0.23, 0.29,
                  0.27, 0.18, 0.08, -0.04, -0.15, -0.22],
        season_b=[-0.28, -0.35, -0.40, -0.42, -0.39, -0.27,
                  -0.09, 0.13, 0.24, 0.26, 0.23, 0.21,
                  0.19, 0.18, 0.18, 0.20, 0.24, 0.30,
                  0.28, 0.18, 0.07, -0.05, -0.15, -0.21],
        noise=0.045, echo=0.7,
        spikes=[(150, 0.30), (471, -0.28), (803, 0.35)]),
    "P6_period5_additive": dict(
        term=5, model=1, rep_si=1, iwm=9, first=2, n_obs=520, n_fct=0,
        trend_ma=13,
        seed=6006, level=250.0, slope=0.05, swing=54.0, swing_len=65,
        season_a=[9.0, 2.0, -4.0, -6.0, -1.0],
        season_b=[7.0, 3.0, -3.0, -7.0, 0.0],
        noise=1.125, echo=-0.2,
        spikes=[(60, 14.0), (222, -12.0), (391, 15.0)]),
    "P7_period4_multiplicative": dict(
        term=4, model=0, rep_si=1, iwm=3, first=2, n_obs=63, n_fct=8,
        seed=7117, level=200.0, slope=0.50, swing=10.0, swing_len=26,
        season_a=[0.06, -0.09, -0.02, 0.05],
        season_b=[0.03, -0.05, -0.04, 0.06],
        noise=0.030,
        spikes=[]),
    "P8_period12_short_3x9": dict(
        term=12, model=0, rep_si=1, iwm=3, first=1, n_obs=108, n_fct=0,
        seed=8015, level=150.0, slope=0.25, swing=20.0, swing_len=54,
        season_a=[-0.10, -0.08, 0.03, 0.01, 0.00, 0.02,
                  0.05, -0.03, -0.01, 0.02, 0.01, 0.07],
        season_b=[-0.10, -0.08, 0.03, 0.01, 0.00, 0.02,
                  0.05, -0.03, -0.01, 0.02, 0.01, 0.07],
        noise=0.012, echo=0.6,
        spikes=[]),
}

I00_BLOCKS = [
    "A. What is first day of the week for original data ? (Sun=1, Mon=2,...,Sat=7)",
    "B. Extend original data by X-13 forecasting data? (Yes=1, No=0)",
    "C. Utilize moving holidays regressor(s)? (Yes=1, No=0)",
    "D. If C is 1, set the value of the moving holidays parameter in X-13 outfile.",
    "E. Utilize outlier regressor(s)? (Yes=1, No=0)",
    "F. Utilize levelshift regressor(s)? (Yes=1, No=0)",
    "G. How many terms in one cycle ? (e.g. 7 for daily data with a weekly cycle)",
    "H. Set the term of the seasonal MA for the initial seasonal factor. (3, 5 or 9)",
    "I. What is the position of the first observation ? (usually 1)",
    "J. Replace extreme SI ratios (X-11 extreme value replacement)? (Yes=1, No=0)",
    "K. If J is 1, set the lower sigma limit of the replacement. (standard: 1.5)",
    "L. If J is 1, set the upper sigma limit of the replacement. (standard: 2.5)",
    "M. Decomposition model. (multiplicative=0, additive=1, log=2)",
]
BLOCK_N = "N. Trend filter. (automatic=0, 9-13-23 rule=1, 5-7 rule=2, or 5, 7, 9, 13, 23)"


def uniform_noise(seed, n):
    """n values, each the sum of four uniforms on [-0.5, 0.5), from a 64-bit
    linear congruential generator."""
    x = seed
    out = []
    for _ in range(n):
        total = 0.0
        for _ in range(4):
            x = (6364136223846793005 * x + 1442695040888963407) % 2**64
            total += (x >> 11) / 2**53 - 0.5
        out.append(total)
    return out


def swing(t, length):
    """Smooth periodic hump between 0 and 1: a triangle wave passed through
    the smoothstep 3x^2 - 2x^3."""
    phase = (t % length) / length
    tri = 1.0 - abs(2.0 * phase - 1.0)
    return tri * tri * (3.0 - 2.0 * tri)


def holiday_regressor(spec, n_total):
    """Holiday indicator minus its mean at each cycle position."""
    step, phase, _ = spec["holiday"]
    term = spec["term"]
    ind = [1.0 if t >= phase and (t - phase) % step == 0 else 0.0
           for t in range(1, n_total + 1)]
    sums = [0.0] * term
    counts = [0] * term
    for i, v in enumerate(ind):
        sums[i % term] += v
        counts[i % term] += 1
    return [v - sums[i % term] / counts[i % term] for i, v in enumerate(ind)]


def series(spec):
    """Return the input series of one case, keyed by file name."""
    term = spec["term"]
    additive = spec["model"] == 1
    n_obs = spec["n_obs"]
    n_total = n_obs + spec["n_fct"]
    noise = uniform_noise(spec["seed"], n_total)
    spikes = dict(spec["spikes"])
    echo = spec.get("echo", 0.0)
    for k in range(term, n_total):
        noise[k] -= echo * noise[k - term]

    reg = hol = None
    if "holiday" in spec:
        beta = spec["holiday"][2]
        reg = holiday_regressor(spec, n_total)
        if additive:
            hol = [beta * r for r in reg]
        else:
            hol = [1.0 + beta * r for r in reg]  # first order of exp()

    obs, fct, ao_file, ls_file = [], [], [], []
    for t in range(1, n_total + 1):
        k = t - 1
        trend = (spec["level"] + spec["slope"] * t
                 + spec["swing"] * swing(t, spec["swing_len"]))
        w = k / (n_total - 1)
        pos = k % term
        season = ((1.0 - w) * spec["season_a"][pos]
                  + w * spec["season_b"][pos])
        irregular = spec["noise"] * noise[k]
        spike = spikes.get(t, 0.0)

        if additive:
            value = trend + season + irregular + spike
        else:
            value = (trend * (1.0 + season) * (1.0 + irregular)
                     * (1.0 + spike))

        if hol is not None:
            value = value + hol[k] if additive else value * hol[k]

        if t > n_obs:
            fct.append(value)
            continue

        if "ao" in spec:
            ao_t, ao_size = spec["ao"]
            ls_t, ls_size = spec["ls"]
            ao = ao_size if t == ao_t else 0.0
            ls = ls_size if t >= ls_t else 0.0
            if additive:
                value = value + ao + ls
            else:
                ao, ls = 1.0 + ao, 1.0 + ls
                value = value * ao * ls
            ao_file.append(ao)
            ls_file.append(ls)
        obs.append(value)

    out = {"i01_org_ser.dat": obs}
    if fct:
        out["i02_fct_ser.dat"] = fct
    if hol is not None:
        out["i03_hol_reg.dat"] = reg
        out["i04_hol_eff.dat"] = hol[:n_obs]
    if "ao" in spec:
        out["i05_aol_eff.dat"] = ao_file
        out["i06_lvs_eff.dat"] = ls_file
    return out


def parameters(spec):
    """The 13 values of i00_inp.dat, blocks A to M."""
    has_hol = "holiday" in spec
    has_ao = "ao" in spec
    return [spec["first"], int(spec["n_fct"] > 0), int(has_hol),
            spec["holiday"][2] if has_hol else 0.0, int(has_ao), int(has_ao),
            spec["term"], spec["iwm"], 1, spec["rep_si"], 1.5, 2.5,
            spec["model"]]


def input_files(spec):
    """Return {file name: bytes} of the in_data/ directory of one case."""
    rule = "-" * 83
    lines = [rule, "Please set following 13 parameters", rule]
    for comment, value in zip(I00_BLOCKS, parameters(spec)):
        lines += [comment, str(value), rule]
    if "trend_ma" in spec:
        lines[1] = "Please set following 14 parameters"
        lines += [BLOCK_N, str(spec["trend_ma"]), rule]
    files = {"i00_inp.dat": "\n".join(lines) + "\n"}
    for name, values in series(spec).items():
        files[name] = "".join("%.10f\n" % v for v in values)
    return {name: text.encode("ascii") for name, text in files.items()}


def differences():
    """Paths of the committed inputs that differ from what is generated."""
    bad = []
    for case, spec in CASES.items():
        in_data = HERE / case / "in_data"
        files = input_files(spec)
        present = ({p.name for p in in_data.iterdir()}
                   if in_data.is_dir() else set())
        for name in sorted(set(files) | present):
            path = in_data / name
            if (name not in files or name not in present
                    or path.read_bytes() != files[name]):
                bad.append(f"{case}/in_data/{name}")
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
    for case, spec in CASES.items():
        in_data = HERE / case / "in_data"
        in_data.mkdir(parents=True, exist_ok=True)
        for name, data in input_files(spec).items():
            (in_data / name).write_bytes(data)
        print("wrote", case)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
