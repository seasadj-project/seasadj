#!/usr/bin/env python3
"""Run X-13ARIMA-SEATS on the reference cases and keep the saved tables.

X-13 runs in a temporary folder. Kept are the saved tables, unchanged, and
choices.json: the filter choices, which X-13 only prints in its output file.

    python tests/x13_reference/run_x13.py PATH_TO_X13AS          # rewrite
    python tests/x13_reference/run_x13.py PATH_TO_X13AS --check  # compare only
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generate import CASES, TABLES, key as file_key  # noqa: E402


def choices(text, errors=""):
    """Filter choices from the printed output of X-13, and the trends it says
    it has replaced values in (only if there are any)."""
    def find(pattern, kind):
        return [kind(v) for v in re.findall(pattern, text)]

    out = {
        "henderson_terms": find(r"Trend filter\s+(\d+)-term Henderson", int),
        "ic_ratios": find(r"I/C ratio\s+(-?[\d.]+)", float),
        "seasonal_ma": find(r"Seasonal filter\s+3 x (\d+) moving average", int),
        "msr": find(r"Pass No\.\s+\d+:\s+Global MSR =\s*([\d.]+)", float),
    }
    replaced = re.findall(r"cycle estimates \(([BCD])\s+(\d+)\)", errors)
    if replaced:
        out["replaced_trends"] = [part + table for part, table in replaced]
    if (len(out["henderson_terms"]), len(out["ic_ratios"]),
            len(out["seasonal_ma"])) != (4, 4, 1) or not out["msr"]:
        raise SystemExit(f"unexpected X-13 output: {out}")
    return out


def run_case(x13, case):
    """{file name: bytes} of the results of one case."""
    key = file_key(case)
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("in.dat", key + ".spc"):
            shutil.copy(HERE / case / name, tmp)
        subprocess.run([x13, key], cwd=tmp, capture_output=True, timeout=60)
        text = (Path(tmp) / f"{key}.out").read_text(encoding="latin-1")
        errors = (Path(tmp) / f"{key}.err").read_text(encoding="latin-1")
        version = re.search(r"Version\s+(\S+\s+Build\s+\d+)", text)
        print(case, "X-13 version", version.group(1) if version else "?")
        exts = TABLES + (("fct",) if CASES[case]["n_fct"] else ())
        out = {f"{key}.{e}": (Path(tmp) / f"{key}.{e}").read_bytes()
               for e in exts}
    lines = (f"  {json.dumps(k)}: {json.dumps(v)}"
             for k, v in choices(text, errors).items())
    out["choices.json"] = ("{\n" + ",\n".join(lines) + "\n}\n").encode("ascii")
    return out


def main(argv):
    if not argv or argv[1:] not in ([], ["--check"]):
        print("usage: run_x13.py PATH_TO_X13AS [--check]")
        return 2
    x13, bad = str(Path(argv[0]).resolve()), 0
    for case in CASES:
        for name, data in run_case(x13, case).items():
            path = HERE / case / name
            if len(argv) == 1:
                path.write_bytes(data)
            elif (not path.is_file() or path.read_bytes().split()
                    != data.split()):
                print("differs:", f"{case}/{name}")
                bad += 1
    if len(argv) == 2:
        print(f"{bad} files differ")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
