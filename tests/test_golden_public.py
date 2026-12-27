"""Public golden cases: compare seasadj with the output of the Fortran90
reference implementation on eight synthetic series (tests/golden_public/).

Pass criteria, on every platform:
  - 23 series files : |a - b| <= 1e-10 + 1e-10*|b|
  - padding values (0 / -999) and weights of 1.0 : exact match
  - discrete decisions (SI replaced and I extremes counts, h_term, swm_term,
    count, the integers of o21_INT) : exact match
On the platforms in BIT_EXACT_PLATFORMS every value of the series files must
in addition be bit-identical.

    python -m pytest tests/test_golden_public.py -v
    python tests/test_golden_public.py        # per-case bit-identity report
"""

import contextlib
import importlib.util
import io
import platform
import re
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
DATA_DIR = TESTS_DIR / "golden_public"
if __name__ == "__main__":  # under pytest, conftest.py does this
    sys.path.insert(0, str(TESTS_DIR.parent / "src"))

from seasadj import decompose, run  # noqa: E402
from seasadj.reg import read_para  # noqa: E402

BIT_EXACT_PLATFORMS = {"win32"}

RTOL = 1e-10
ATOL = 1e-10

CASES = [
    "P1_period7_multiplicative", "P2_period7_log", "P3_period12_multiplicative",
    "P4_period12_additive", "P5_period24_log", "P6_period5_additive",
    "P7_period4_multiplicative", "P8_period12_short_3x9",
]

SERIES_FILES = [
    "o01_org.dat", "o07_adj.dat", "o08_TC1.dat", "o09_SI1.dat",
    "o10_S1p.dat", "o11__S1.dat", "o12__A1.dat", "o13_TC2.dat",
    "o14_SI2.dat", "o15_S2p.dat", "o16__S2.dat", "o17__A2.dat",
    "o18_TC3.dat", "o19__I3.dat", "o22_SI1w.dat", "o23_SI1r.dat",
    "o24_SI2w.dat", "o25_SI2r.dat", "o26_IBw.dat", "o27__C1.dat",
    "o28_ICw.dat", "o29__D1.dat", "o30_SI3.dat",
]
PAD_VALUES = {0.0, -999.0}
WEIGHT_FILES = {"o22_SI1w.dat", "o24_SI2w.dat", "o26_IBw.dat", "o28_ICw.dat"}

# fields of Decomposition and the files they correspond to
# (docs/file-formats.md, section 4)
API_FIELDS = {
    "prior_adjusted": "o07_adj.dat",
    "seasonal": "o16__S2.dat",
    "adjusted": "o17__A2.dat",
    "trend": "o18_TC3.dat",
    "irregular": "o19__I3.dat",
}

# decisions printed on the console, by their names in the result of run() and
# in Decomposition.diagnostics
DECISIONS = ("si_replaced", "irregular_extremes", "h_terms_all", "swm_term",
             "msr_count")


class Comparison:
    """Accumulated result of comparing one case."""

    def __init__(self, case, mode):
        self.case = case
        self.mode = mode
        self.values = 0
        self.identical = 0
        self.max_rel = 0.0
        self.errors = []      # violations of the all-platform criteria
        self.bit_diffs = []   # values that are not bit-identical

    def series(self, name, act, exp):
        if len(act) != len(exp):
            self.errors.append(f"{self.case}/{name}: {len(act)} values,"
                               f" expected {len(exp)}")
            return
        for line, (a, b) in enumerate(zip(act, exp), start=1):
            self.values += 1
            if a.hex() == b.hex():
                self.identical += 1
                continue
            rel = abs(a - b) / abs(b) if b != 0.0 else abs(a - b)
            self.max_rel = max(self.max_rel, rel)
            text = (f"{self.case}/{name} line {line}: {a!r} != {b!r}"
                    f" (relative difference {rel:.3e})")
            self.bit_diffs.append((name, rel, text))
            exact = b in PAD_VALUES or (name in WEIGHT_FILES and b == 1.0)
            within = a == b if exact else abs(a - b) <= ATOL + RTOL * abs(b)
            if not within:
                self.errors.append(text)

    def decision(self, name, act, exp):
        if act != exp:
            self.errors.append(f"{self.case}/{name}: {act} != {exp}")

    def failures(self):
        out = list(self.errors)
        if sys.platform in BIT_EXACT_PLATFORMS:
            out += [text for _, _, text in self.bit_diffs]
        return out


def read_series(path):
    """One value per line; tolerates CR and blanks of the Fortran output."""
    values = []
    for line in path.read_text(encoding="ascii").splitlines():
        tokens = line.split()
        if tokens:
            values.append(float(tokens[0]))
    return values


def numeric_tokens(path):
    values = []
    for token in path.read_text(encoding="ascii").split():
        try:
            values.append(float(token))
        except ValueError:
            pass
    return values


def console_decisions(text):
    """The discrete decisions printed by the Fortran program."""
    sig = re.search(r"trend bias corr : sig =\s*([\d.]+)", text)
    return {
        "si_replaced": [(int(a), int(b)) for a, b in re.findall(
            r"SI replaced =\s*(\d+)\s*SI checked =\s*(\d+)", text)],
        "irregular_extremes": [(int(a), int(b)) for a, b in re.findall(
            r"I extremes =\s*(\d+)\s*I checked =\s*(\d+)", text)],
        "h_terms_all": [int(v) for v in re.findall(r"h_term =\s*(\d+)", text)],
        "swm_term": int(re.search(r"swm_term =\s*(\d+)", text).group(1)),
        "msr_count": int(re.search(r"count\s+=\s*(\d+)", text).group(1)),
        "bias_sig": float(sig.group(1)) if sig else None,
    }


def compare_file_mode(case):
    src = DATA_DIR / case
    result_of = Comparison(case, "run()")
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        shutil.copytree(src / "in_data", wd / "in_data")
        with contextlib.redirect_stdout(io.StringIO()):
            result = run(wd)
        out, expected = wd / "out_data", src / "expected"

        for name in SERIES_FILES:
            result_of.series(name, read_series(out / name),
                             read_series(expected / name))

        rows = [len((d / "o20_SUM.dat").read_text(encoding="ascii")
                    .splitlines()) for d in (out, expected)]
        result_of.decision("o20_SUM.dat rows", *rows)

        act = numeric_tokens(out / "o21_INT.dat")
        exp = numeric_tokens(expected / "o21_INT.dat")
        result_of.decision("o21_INT.dat tokens", len(act), len(exp))
        for k, (a, b) in enumerate(zip(act, exp), start=1):
            if b == int(b) and a == int(a):
                result_of.decision(f"o21_INT.dat token {k}", a, b)
            elif not abs(a - b) <= 1.5e-5:  # printed with 5 decimals
                result_of.errors.append(
                    f"{case}/o21_INT.dat token {k}: {a} != {b}")

    console = console_decisions(
        (src / "console.log").read_text(encoding="ascii"))
    for key in DECISIONS:
        result_of.decision(key, result[key], console[key])
    if result["params"]["model"] == 2:
        sig = console["bias_sig"]
        if sig is None or not abs(result["bias_sig"] - sig) <= 1.5e-5:
            result_of.errors.append(
                f"{case}/bias_sig: {result['bias_sig']} != {sig}")
    else:
        result_of.decision("bias_sig", None, console["bias_sig"])
    return result_of


def compare_decompose(case):
    """The same case through decompose(), with the arguments taken from
    i00_inp.dat and the series files."""
    src = DATA_DIR / case
    (ini_o_day, forecasting, reg_hol, hol_reg_p, reg_ao, reg_ls, term,
     iwm_term, ft_o, rep_si, sig_l, sig_u, model, trend_ma, ic_method) = read_para(
         str(src / "in_data" / "i00_inp.dat"))

    def series(used, name):
        return read_series(src / "in_data" / name) if used else None

    result = decompose(
        read_series(src / "in_data" / "i01_org_ser.dat"), term,
        first_position=ini_o_day,
        model=("multiplicative", "additive", "log")[model],
        forecast=series(forecasting, "i02_fct_ser.dat"),
        holiday_effect=series(reg_hol, "i04_hol_eff.dat"),
        holiday_regressor=series(reg_hol, "i03_hol_reg.dat"),
        holiday_coef=hol_reg_p,
        ao_effect=series(reg_ao, "i05_aol_eff.dat"),
        ls_effect=series(reg_ls, "i06_lvs_eff.dat"),
        seasonal_ma=iwm_term, replace_extreme=bool(rep_si),
        sigma=(sig_l, sig_u), ft_o=ft_o,
        trend_ma={0: None, 1: "9-13-23", 2: "5-7"}.get(trend_ma, trend_ma))

    result_of = Comparison(case, "decompose()")
    for field, name in API_FIELDS.items():
        result_of.series(name, getattr(result, field),
                         read_series(src / "expected" / name))
    console = console_decisions(
        (src / "console.log").read_text(encoding="ascii"))
    for key in DECISIONS:
        result_of.decision(key, result.diagnostics[key], console[key])
    return result_of


def _check(result_of):
    failures = result_of.failures()
    assert not failures, (f"{len(failures)} mismatches, first ones:\n"
                          + "\n".join(failures[:10]))


def test_case_set():
    found = sorted(p.name for p in DATA_DIR.glob("P*") if p.is_dir())
    assert found == CASES


@pytest.mark.parametrize("case", CASES)
def test_file_mode(case):
    _check(compare_file_mode(case))


@pytest.mark.parametrize("case", CASES)
def test_decompose(case):
    _check(compare_decompose(case))


def test_inputs_regenerate():
    spec = importlib.util.spec_from_file_location("golden_public_generate",
                                                  DATA_DIR / "generate.py")
    generate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generate)
    assert sorted(generate.CASES) == CASES
    assert generate.differences() == []


def report():
    """Print how close each case is to the Fortran output. Returns the exit
    status according to the pass criteria of the current platform."""
    row = "{:<28}{:<13}{:>8}{:>15}{:>14}  {}"
    print(row.format("case", "mode", "values", "bit-identical",
                     "max rel diff", "1e-10 and decisions"))
    status = 0
    for case in CASES:
        for compare in (compare_file_mode, compare_decompose):
            r = compare(case)
            print(row.format(r.case, r.mode, r.values, r.identical,
                             f"{r.max_rel:.2e}",
                             "FAIL" if r.errors else "ok"))
            for name in sorted({n for n, _, _ in r.bit_diffs}):
                rels = [rel for n, rel, _ in r.bit_diffs if n == name]
                print(f"    {name}: {len(rels)} values not bit-identical,"
                      f" max rel diff {max(rels):.2e}")
            for text in r.errors[:10]:
                print("    " + text)
            if r.failures():
                status = 1
    print(f"platform: {sys.platform} {platform.machine()},"
          f" Python {platform.python_version()}")
    print("bit identity required on this platform:",
          "yes" if sys.platform in BIT_EXACT_PLATFORMS else "no")
    print("result:", "FAIL" if status else "PASS")
    return status


if __name__ == "__main__":
    sys.exit(report())
