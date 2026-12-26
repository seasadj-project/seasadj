# Changelog

## Unreleased

- Docs: README links that are directly followed by punctuation now use
  reference-style Markdown, so tools that read the README as plain text no
  longer pick up URLs with a trailing `).` (which led to 404 pages). The
  rendered README is unchanged.
- Docs: `docs/api.md` now lists the differences between `seasadj` 1.x and
  X-11 as implemented in X-13ARIMA-SEATS, with their effect on one monthly
  series. It also describes two known issues of 1.x on short series (the 3x9
  seasonal filter below 10 cycles and the 23-term Henderson filter below 23
  values) and the seasonal movement in the trend of the log model. The
  README links to it. No change to the package code.

## 1.1.3 - 2026-12-18

- Added: six public golden cases (`tests/golden_public/`): synthetic series
  with the output of the Fortran reference implementation, checked by
  `tests/test_golden_public.py` (bit-identical on Windows, within 1e-10
  elsewhere). Tests and documentation only; no change to the package code.
- Docs: README (English and Japanese) gained a section asking users to report
  how `seasadj` worked on their data and what could be improved ("Tell us how
  it worked and what could be improved"), with a pointer near the top.
- Added: GitHub issue forms for bug reports, comparison / usage reports and
  questions (`.github/ISSUE_TEMPLATE/`); blank issues are disabled. GitHub
  issues are the only contact channel.
- Unchanged: numerical results are bit-identical to v1.0.x.

## 1.1.2 - 2026-12-13

- Fixed: input containing NaN or infinite values is now rejected with
  `SeasadjError` (before, the results silently became NaN, or the call failed
  with `ZeroDivisionError`) (#14).
- Fixed: a series with no variation (for example a constant series) raises
  `SeasadjError` instead of `ZeroDivisionError` (#14).
- Fixed: `decompose()` and CSV mode no longer write an `ERROR:` line to
  standard output when they fail; CSV mode reported the error twice (#14).
- Changed: `period`, `first_position`, `ft_o` and `seasonal_ma` accept integer
  types such as `numpy.int64`; a wrong type is rejected with a message that
  says so (`period=7.0`). `sigma` that is not a (lower, upper) pair raises
  `SeasadjError` instead of `TypeError` (#14).
- Changed: the CSV error messages for empty or non-numeric cells now name the
  column, and the over-length messages state the limit and what to do (#14).
- Unchanged: numerical results for valid input are bit-identical to v1.0.x.

## 1.1.1 - 2026-12-13

- Fixed: when the observations and the forecast extension are each within
  7,300 but their sum exceeds it, `decompose()` and the file mode now raise
  `SeasadjError` instead of an `IndexError` (#9).
- Fixed: the sdist now includes `tests/conftest.py`, so the tests run from an
  unpacked sdist (#8).
- Fixed: the links in the README did not work on the PyPI project page; they
  are now absolute URLs. `project.urls` gained Documentation, Issues and
  Changelog.
- Docs: new `docs/api.md` and `docs/tutorial.md`; README sections on the
  algorithm, the X-13 pre-adjustment, and the data-length limit (#10).
- Docs: README gained a "Related software" section, the required Python
  version and Windows note, where the documentation lives, the data-length
  limit and `--first-position` notes for CSV mode, and an updated description
  of the bundled tests.
- Changed: pull requests are now accepted after prior discussion in an issue
  and agreement to the CLA (`CONTRIBUTING.md`, `CLA.md`, pull request
  template). Changes that alter numerical results are not accepted during
  v1.x.
- Added: `CITATION.cff`.
- Tests: CI now covers every declared Python version (3.10-3.14); tests
  for the total-length limit.
- Unchanged: numerical results are bit-identical to v1.0.x.

## 1.1.0 - 2026-10-04

- Added: **CSV mode** for the command line. `seasadj data.csv --period 7`
  reads one value column from a CSV file (header, date column and column
  choice are handled; the date column is only copied to the output as a label
  and is never interpreted), runs `decompose()` and writes
  `date,observed,prior_adjusted,trend,seasonal,irregular,adjusted` to
  `<input>_seasadj.csv` (or `-o PATH`, `-o -` for standard output), with a
  short run summary on standard error (`--quiet` to suppress). Options:
  `--column`, `--date-column`, `--no-header`, `--first-position`, `--model`,
  `--seasonal-ma`, `--sigma`, `--no-replace-extreme`, `--version`. Errors are
  reported as messages (non-numeric cells with the row number), not
  tracebacks. `seasadj <workdir>` keeps working exactly as before.
- Added: `docs/file-formats.md` documenting the working-directory (file-mode)
  input and output files: the 13 parameter blocks of `i00_inp.dat`,
  `i01`-`i06`, `o01`-`o25`, edge padding conventions and a minimal run.
- Added: `py.typed` marker, so type checkers use the package's annotations.
- Fixed: the file mode (`seasadj <workdir>`) crashed with a raw
  `FileNotFoundError` for pip-installed users whose working directory has no
  `para/`. Each weight file is now taken from `<workdir>/para/` if present,
  otherwise from the copy bundled in the package (the two are identical).
  A missing `in_data/i00_inp.dat` or `i01_org_ser.dat` now reports the expected
  layout.
- Fixed: the bibliographic record for Arita (2022) in `paper.bib` gave the
  wrong page range (353-361); the correct range is 363-383. The Citation
  section of both READMEs now carries volume, issue and pages as well.
- Docs: removed the placeholder `TODO` markers from `paper.md`, and the
  outdated statement that a follow-up methods paper is in preparation for
  the Statistical Journal of the IAOS.
- Tests: added even-period coverage (periods 2, 4, 12, 24 across all three
  models, including recovery of a known seasonal pattern) and boundary-condition
  tests for the three minimum-length rules.
- Fixed: `decompose()`/file mode raised an unhandled `IndexError` when the
  input length was exactly `max_t` (7300) observations with no forecast
  extension (a valid input). `weekday` now has one extra slot of headroom and
  `week()` no longer clamps at `max_t`, matching its docstring. The affected
  case is the only one that previously crashed, so results for all inputs
  that already worked are bit-identical. The `xfail` marker on
  `test_max_t_upper_bound_succeeds_at_limit` is removed.
- Docs: clarified what `first_position` does (docstring and READMEs): it
  declares the position of `data[0]`, and does not normally change the
  decomposition.
- Tests: added `tests/test_cli.py` (CSV mode, `para/` fallback, error paths).
- Unchanged: numerical results are bit-identical to v1.0.x.

## 1.0.1 - 2026-08-06

- Fixed: `seasadj.__version__` reported `0.1.0` instead of the released
  version.
- Added: `examples/` with a reproduction of the Arita (2022) daily
  COVID-19 seasonal adjustment analysis on public JHU CSSE data
  (documentation only; not part of the installed package).
- Docs: README (English and Japanese) and docstring improvements,
  including removal of an outdated "in preparation" citation note.

No changes to numerical behavior — `src/seasadj/` differs from 1.0.0 only
in docstrings, comments, and the `__version__` string; still bit-identical
to Fortran90 Ver16_00.

## 1.0.0 - 2026-07-06

First public release on PyPI. Numerical behavior is unchanged from 0.1.0
(bit-identical to Fortran90 Ver16_00); this release reflects documentation
and metadata updates from the pre-publication review only.

- Pre-publication documentation review (README updates).
- No changes to `src/seasadj/`.

## 0.1.0 - 2026-07-05

Initial release. Python port of the Fortran90 `seasonal_adj` program
(Ver16_00): X-11 style seasonal decomposition generalized to an arbitrary
cycle length, with multiplicative, additive and log-additive modes, X-11
extreme SI-ratio replacement, and the Thomson & Ozaki (2002) trend bias
correction for the log model.

- `decompose()` / `Decomposition`: the Pythonic, in-memory API.
- `run()` / `seasadj` CLI: the Fortran-compatible, file-based mode
  (`in_data/` + `para/` in, `out_data/` out).
