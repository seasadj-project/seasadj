---
title: 'seasadj: X-11 style seasonal adjustment for arbitrary cycle lengths'
tags:
  - Python
  - seasonal-adjustment
  - time-series
  - decomposition
  - X-11
  - trend
  - seasonality
authors:
  - name: Tetsuma ARITA
    orcid: 0000-0003-1335-4572
    affiliation: 1
affiliations:
  - name: Bank of Japan, Japan
    index: 1
date: 1 September 2026
bibliography: paper.bib
---
# Summary

Seasonal adjustment removes recurring within-cycle patterns from a time
series so that the underlying trend and genuinely new movements can be
seen. The X-11 method [@Shiskin1967; @Dagum1988], which forms the core of
the U.S. Census Bureau's X-13ARIMA-SEATS [@X13Manual], decomposes a series
into trend-cycle, seasonal, and irregular components through iterated
moving averages, with data-driven selection of the seasonal and trend
filters and replacement of extreme values. `seasadj` implements the X-11
procedure generalized to an arbitrary seasonal period: period 7 for the
day-of-week cycle of daily data, period 24 for the daily cycle of hourly
data, or any other cycle length. It is designed to work together with
X-13ARIMA-SEATS rather than replace it: estimation of holiday, outlier,
and level-shift effects and forecast extension are left to a RegARIMA
pre-adjustment such as X-13ARIMA-SEATS, while the X-11 core is
reimplemented here with the period as a parameter.

`seasadj` provides multiplicative, additive, and log-additive
decomposition modes; the log-additive mode includes the trend bias
correction of @ThomsonOzaki2002. The generalized X-11 core covers
automatic seasonal filter selection (3x3, 3x5, or 3x9) by the moving
seasonality ratio, automatic selection of the Henderson trend filter
length, and X-11 extreme-value replacement of seasonal-irregular (SI)
ratios [@JDemetraX11]. The package is pure Python with no third-party
dependencies and offers two interfaces: a `decompose()` function that
returns all components together with diagnostics, and a file-based
command-line mode compatible with the original Fortran research
implementation.

# Statement of need

The standard production tools for seasonal adjustment are built around
monthly and quarterly data. Yet series observed at higher frequencies are
increasingly common in official statistics, epidemiology, and business
monitoring, and they carry seasonality at other periods — most typically a
day-of-week cycle in daily data. The COVID-19 pandemic made this need
concrete: daily case counts in many countries showed strong day-of-week
reporting patterns that had to be removed before the epidemic's momentum
could be assessed, which is precisely the analysis in @Arita2022 using the
method implemented in this package.

The intended users are analysts of official statistics, epidemiological
surveillance series, and operational business time series who already
work with the classical X-11 method and want to keep its automatic
filter selection and diagnostics at other frequencies, as well as
researchers who want a dependency-free, scriptable X-11 building block.
For these users, methodological continuity matters: moving from monthly
to daily data should not force a switch to a different decomposition
philosophy with different filters, diagnostics, and interpretation.

# State of the field

Production implementations of the classical X-11 method are bound to
monthly and quarterly data: the X-11 core of X-13ARIMA-SEATS
[@X13Manual] accepts only periods 12 and 4, and wrappers such as the R
package `seasonal` [@SaxEddelbuettel2018] inherit that restriction. For
other frequencies, three families of open tools exist. Loess-based
smoothers — STL [@Cleveland1990] and its multi-seasonal extension MSTL
[@Bandara2025], both available in `statsmodels` [@Seabold2010] — accept
any period but follow a different decomposition philosophy. The R
package `dsa` [@Ollech2021] adjusts daily series for seasonal and
calendar effects. Closest to `seasadj` is the modified X-11 method of
JDemetra+ 3.x [@WebelSmyk2024], available through R packages on a Java
runtime, which handles any periodicity, including fractional ones, and
several superimposed seasonal patterns. It is, however, a redesign
rather than a parameterization of the classical procedure: it lacks the
classical data-driven selection of the trend-cycle and seasonal filters
[@Webel2026a].

`seasadj` fills the remaining gap. It keeps the classical X-11
procedure intact — automatic seasonal filter selection by the moving
seasonality ratio, automatic Henderson filter selection, and
extreme-value replacement — and changes only the seasonal period, so
that diagnostics and their interpretation carry over from monthly
practice. It is the Python implementation of the method used in
@Arita2022, which was developed independently of the JDemetra+
extension, and it runs wherever Python does, without a Java or R
toolchain. Contributing to JDemetra+ instead would have served neither
purpose: making that published method reproducible, and offering a
dependency-free Python component. The scope is deliberately narrower
than that of JDemetra+: one integer period per run, and filter
selection thresholds that keep their monthly values. Redesigning those
thresholds for other periods is an open research question [@Webel2026b].

# Software design

The package reimplements only the X-11 core. Estimation of holiday,
outlier, and level-shift effects and forecast extension are left to a
RegARIMA pre-adjustment such as X-13ARIMA-SEATS, which has a proven
track record; `seasadj` accepts its output as prior-adjustment factors
and a forecast extension. This keeps the package small and lets
institutions retain their existing pre-treatment workflow while
replacing only the decomposition core. That stage has period limits of
its own: X-13ARIMA-SEATS accepts seasonal periods up to 12 by default,
which covers period 7, while period 24 requires rebuilding the program
with a larger limit [@X13Manual, secs. 2.8 and 7.15].

Within the core, the period is a parameter of every step bound to the
cycle: the centred moving average of the initial trend, the SI ratios
and the seasonal moving averages applied at each cycle position, the
moving seasonality ratio, and extreme-value replacement. The decision
rules of monthly X-11 are kept for every period: the Henderson trend
filter is chosen from 9, 13, or 23 terms with the thresholds 1.0 and
3.5, the seasonal moving average with the moving-seasonality-ratio
thresholds 2.5, 3.5, 5.5, and 6.5, and the filter weights are read from
fixed tables. The only filter generated in closed form is the
$(2p-1)$-term Henderson filter, for period $p$, that smooths the
seasonal factors in the trend bias correction of @ThomsonOzaki2002.
Keeping the monthly rules is a deliberate choice for version 1.x:
period-dependent rules would change numerical results.

`seasadj` is pure Python with no third-party dependencies. In
official-statistics settings this keeps the code auditable end to end and
installation friction-free; performance is not a limiting factor because
the X-11 procedure consists of moving averages whose cost is essentially
linear in the series length.

Two interfaces expose the same engine: the `decompose()` API, which
returns all components together with diagnostics, and a file-based mode
whose input and output formats are compatible with the author's Fortran
research implementation. The file mode is also the package's verification
harness: it lets the Python implementation run on inputs identical to
those of the Fortran reference. A frozen suite of seven golden tests,
spanning all three decomposition modes, even and odd periods,
extreme-value replacement on and off, and holiday regression, matches
the reference bit for bit on Windows; its data are not redistributable.
So that anyone can check the agreement, six public golden cases,
generated synthetically and run through the Fortran reference, are
distributed with the repository. Continuous integration checks them on
Linux and Windows with Python 3.10–3.14: results are bit-identical on
Windows (79,602 values) and agree within 1e-10, with identical discrete
choices, on Linux, where 279 values of the two log-model cases differ
in the last bits (largest relative difference 1.1e-14). The remaining
tests check the decomposition identity, the equivalence of the API and
file modes, and input validation on artificial data.

# Research impact statement

The method implemented in `seasadj` was developed for, and used in,
published research: @Arita2022 applied it to daily COVID-19 case counts
from seven countries to separate day-of-week reporting patterns from the
underlying course of the epidemic. Until now the method existed only as
an unpublished Fortran research program, so that analysis could not be
reproduced or extended without access to the author's environment;
`seasadj` makes the method installable by anyone: the `examples/`
directory rebuilds that analysis for the paper's seven countries from
public data with `pip install seasadj` alone, and documents where it
necessarily departs from the published run. Building on that use, the
author extended the method with extreme SI-ratio replacement generalized
to arbitrary periods, additive and log-additive decomposition modes, and
trend bias correction after the log transformation [@ThomsonOzaki2002];
`seasadj` makes these extensions available to other researchers rather
than leaving them in a private research program.

# AI usage disclosure

`seasadj` was developed with substantial assistance from Anthropic's
Claude models. Claude Opus 5.5 and Claude Sonnet 5.5 were used through
the Claude Code agent from October to December 2026; Claude Fable was
used for part of the period from June to November 2026, and its
version, like those of the models used before October 2026, was not
recorded. AI assistance was used for some revisions of the Fortran
reference implementation in 2026, to port that implementation to
Python, to write tests and documentation, and to draft and edit this
paper. The Fortran program used in @Arita2022 predates this
assistance. Some commits, pull-request merges, and a release tag
were made by the AI agent at the author's instruction. The author
reviewed, corrected, and verified all AI output, and made the core
design decisions: the method itself, its generalization of X-11 to
arbitrary periods, the division of labour with RegARIMA pre-adjustment,
and the scope of the package. Correctness of the port does not rest on
code review alone: it is checked against the Fortran reference by the
golden tests described above.

# Acknowledgements

This work received no external funding.

# Conflicts of interest

The author is employed by the Bank of Japan and developed `seasadj` in
a personal capacity. The views expressed are the author's own and do
not necessarily reflect those of the Bank of Japan. `seasadj` is
distributed under the AGPL-3.0-or-later, and the author also offers it
under separate commercial licences.

# References
