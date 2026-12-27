# Contributing

Thank you for your interest in `seasadj`! Bug reports, feature suggestions
and usage questions are all very welcome. GitHub issues are the single
channel for all of them, and the way to reach the maintainer.

## Reporting a bug

Please open an issue and include, where possible:

- the `seasadj` version (`pip show seasadj`), your Python version and OS;
- what you ran — ideally a minimal example, e.g. a short synthetic series
  and the `decompose()` call, or the input files for file mode;
- what you expected and what actually happened (for questions about
  numerical results, the relevant output values; for errors, the
  traceback).

## Seeking support

Usage questions are welcome as issues too — for example, how to prepare
pre-adjustment factors with X-13ARIMA-SEATS, or how to choose parameters
for your data. There is no separate mailing list or forum; please don't
hesitate to open an issue.

## Suggesting changes

Feature requests and improvement ideas are welcome — please open an issue
describing the change and the use case behind it.

**Pull requests are accepted too**, under these conditions:

1. **Discuss it in an issue first**, describing the change and the reason for
   it. Small fixes such as typos can skip this step.
2. **Agree to the CLA.** Write "I have read and agree to the seasadj CLA" in
   the pull request description (see [CLA.md](CLA.md)). The CLA is needed
   because the project is dual-licensed (AGPL-3.0-or-later, plus separately
   negotiated licenses where the AGPL doesn't fit — see
   [LICENSE](LICENSE) and the "License / Commercial use" section of the
   [README](README.md)); you keep the copyright in your contribution.
3. **The tests must pass** (`python -m pytest tests/ -v`), and new features
   need tests.

**Changes that alter numerical results are not accepted during v2.x.** All
v2.x releases give the same output for the same input on the same platform,
bit for bit (see section 7 of [docs/api.md](docs/api.md)). There is one
exception, a bug fix in 2.1.0: where the estimated trend was zero or negative
(multiplicative and log models), the results differ from 2.0.0. Proposals that
would change numbers are welcome as issues for discussion only. For the change of
the numbers from 1.x to 2.0, see
[docs/changes-in-2.0.md](docs/changes-in-2.0.md).

`seasadj` has a single maintainer, so replies may take some time.
