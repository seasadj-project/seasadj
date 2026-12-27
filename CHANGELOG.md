# Changelog

## 2.1.0 - 2026-12-27

**Results change only for series whose estimated trend was zero or negative at
some point** (multiplicative and log models). For all other series they are
bit-identical to 2.0.0 on the same platform. `decompose()` now issues a
`SeasadjWarning` when this happens, so no warning means no change. To keep the
old results, install `seasadj==2.0.0`.

Fixed:

- Version 2.0.0 could return a negative trend and negative seasonally adjusted
  values for a positive series, around very large jumps. Such trend values are
  now replaced from the nearest positive ones, as in X-13ARIMA-SEATS: in all
  four trends of the multiplicative model and in the final trend of the log
  model. The additive model is not affected. If there is no positive value to
  use, `SeasadjError` is raised.

Added:

- `SeasadjWarning` (a `UserWarning`), issued by `decompose()` when trend values
  were replaced, and `diagnostics["trend_fixed"]`, which lists them. CSV mode
  prints the warning to standard error, with `--quiet` as well; file mode prints
  lines that start with `WARNING:`. If your program turns warnings into errors,
  it will stop at these series.
- `ic_ratio_method` (`--ic-ratio-method`, and block O in file mode): the formula
  of the I/C ratio that chooses the trend filters. The default, `"absolute"`, is
  the formula of 2.0.0 and is recommended. `"x13"` is the formula of
  X-13ARIMA-SEATS, for comparing with it; see
  [docs/api.md](docs/api.md#formula-of-the-ic-ratio).
- `tests/x13_reference/`: four more series with the tables saved by
  X-13ARIMA-SEATS, in which trend values are replaced.

File mode, one incompatibility:

- If `i00_inp.dat` has two or more non-blank lines after the value of block N,
  such as notes, they were ignored before. They are now read as block O, or stop
  the run with an error. Remove them, or put a complete block O (two comment
  lines and the value 0) before them. Files without block N are not affected.

Documentation:

- `docs/api.md` said that one known difference from X-13ARIMA-SEATS, the assumed
  I/C ratio that is not carried over, had made no difference in any series
  compared. In a larger comparison it did, in 13 of 276 runs; the page now
  tells when and how much. This is not a change of the calculation.

## 2.0.0 - 2026-12-27

**The results are different from 1.x for the same input.** The calculation now
follows the X-11 procedure of X-13ARIMA-SEATS step by step. At periods 12 and 4
the results agree with those of X-13ARIMA-SEATS (Version 1.1 Build 62) to
within rounding, in the range that has been compared. There is no option that
brings back the 1.x calculation; to keep it, install `seasadj<2`. See
[docs/changes-in-2.0.md](docs/changes-in-2.0.md) for what to check when
upgrading and how much the results move.

Changed:

- Extreme values of the irregular are now treated as well as those of the SI
  ratios, and the trend is estimated four times instead of two (parts B, C and
  D of X-11, and the final trend).
- Extreme SI ratios: the windows for the standard deviation, the values left
  out of it and the replacement values follow X-13ARIMA-SEATS. As a result,
  **`first_position` now affects the results**; set it if the data do not start
  at position 1 of a cycle.
- The moving seasonality ratio (MSR), which chooses the final seasonal filter,
  is calculated as in X-13ARIMA-SEATS. `diagnostics["msr_ratio"]` is `999.99`
  instead of `inf` when the seasonal factors do not change and `nan` when there
  are fewer than five complete cycles; `msr_count` has no upper limit of 6 any
  more.
- Henderson filters: 5 or 7 terms at period 4 (before, 9, 13 or 23 at every
  period); 23 terms are no longer used for the first trend.
- Filter weights have full precision instead of three decimals (except the end
  weights of the 3x9 filter, which X-13ARIMA-SEATS also rounds), and the ends
  of the seasonal factors are treated as in X-13ARIMA-SEATS.
- Log model: the trend bias correction uses the irregular of part C, forecast
  extension included.
- At least 23 values are required, forecast extension included.
- `ft_o` accepts only `1`.
- The guarantee that numerical results stay the same now covers the 2.x series
  (`CONTRIBUTING.md`, section 7 of `docs/api.md`).

Added:

- `trend_ma` (`--trend-ma`, optional parameter N of the file mode): the rule or
  the number of terms of the Henderson trend filters.
- `diagnostics`: `h_terms_all`, `sum_ratios_all` and `irregular_extremes`.
  `internals`: `wIb`, `C1`, `wIc`, `D1` and `SI3`. File mode: output files
  `o26` to `o30`.
- `tests/x13_reference/`: six synthetic monthly and quarterly series with the
  tables saved by X-13ARIMA-SEATS, checked by `tests/test_x13_reference.py`.
- Two public golden cases (period 4, and a short monthly series with the 3x9
  filter). The other six were made again with the Fortran version Ver17_00, and
  the inputs of three of them were changed.
- `docs/changes-in-2.0.md`: upgrading, the differences between 1.x and
  X-13ARIMA-SEATS, and two known issues of 1.x.

Fixed:

- Wrong results near the middle of the series when the 3x9 seasonal filter was
  used on fewer than 10 cycles.
- Wrong trend when the 23-term Henderson filter was used on fewer than 23
  values.

Removed:

- File mode no longer reads the weight files in `para/` of the working
  directory. The tables in the package are always used.

Docs:

- The README, the tutorial, `docs/api.md`, `docs/file-formats.md` and the
  examples describe version 2. The examples no longer say that every country
  shows a Monday dip, which was not the case.
- README links that are directly followed by punctuation now use
  reference-style Markdown, so tools that read the README as plain text no
  longer pick up URLs with a trailing `).` (which led to 404 pages).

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
