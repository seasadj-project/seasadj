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
length, and the X-11 treatment of extreme values in both the
seasonal-irregular (SI) ratios and the irregular component [@X13Manual;
@JDemetraX11]. The package is pure Python with no third-party
dependencies and offers two interfaces: a `decompose()` function that
returns all components together with diagnostics, and a file-based
command-line mode compatible with the original Fortran research
implementation.

# Statement of need

The standard production tools for seasonal adjustment are built around
monthly and quarterly data. Yet series observed at higher frequencies
are increasingly common in official statistics, epidemiology, and
business monitoring, and they carry seasonality at other periods — most
typically a day-of-week cycle in daily data. The COVID-19 pandemic made
this need concrete: daily case counts in many countries showed strong
day-of-week reporting patterns that had to be removed before the
epidemic's momentum could be assessed, which is precisely the analysis
in @Arita2022 using an earlier version of the method implemented in this
package.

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

`seasadj` fills the remaining gap. It keeps the classical X-11 procedure
intact — automatic seasonal filter selection by the moving seasonality
ratio, automatic Henderson filter selection, and extreme-value treatment
— and changes only the seasonal period, so that diagnostics and their
interpretation carry over from monthly practice. At periods 12 and 4,
its results agree to within rounding with X-13ARIMA-SEATS in the range
compared: default settings without prior adjustment (see Software
design). It continues the method used in @Arita2022, which was developed
independently of the JDemetra+ extension, and it runs wherever Python
does, without a Java or R toolchain. Contributing to JDemetra+ instead
would have served neither purpose: making the method behind that
published analysis available, and offering a dependency-free Python
component. The scope is deliberately narrower than that of JDemetra+:
one integer period per run, and filter selection rules that, at periods
other than 12 and 4, are those of monthly X-11. Redesigning those rules
for other periods is an open research question [@Webel2026b].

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
moving seasonality ratio, and extreme-value treatment. X-11 defines
decision rules only for monthly and quarterly data. The Henderson trend
filter therefore follows the quarterly rule (5 or 7 terms) at period 4
and the monthly rule (9, 13, or 23 terms, with the thresholds 1.0 and
3.5) at every other period; the seasonal moving average is chosen with
the moving-seasonality-ratio thresholds 2.5, 3.5, 5.5, and 6.5 at every
period. Using the monthly rules where no standard exists is a choice of
this package; the `trend_ma` argument selects either trend rule or a
fixed length. The filter weights are read from bundled tables, except
that the Henderson filter smoothing the seasonal factors in the trend
bias correction, whose length depends on the period, is computed in
closed form at periods other than 4.

`seasadj` is pure Python with no third-party dependencies. In
official-statistics settings this keeps the code auditable end to end
and installation friction-free. Performance is not a limiting factor: in
our tests, series of the maximum accepted length, 7,300 values, took
less than four seconds.

Two interfaces expose the same engine: the `decompose()` API, which
returns all components together with diagnostics, and a file-based mode
whose input and output formats are compatible with the author's Fortran
research implementation.

Verification rests mainly on comparison with X-13ARIMA-SEATS, a separate
program, at periods 12 and 4. The repository contains ten synthetic
monthly and quarterly series, covering the three decomposition modes,
with the tables saved by X-13ARIMA-SEATS Version 1.1 Build 62, run with
automatic filter selection (one trend filter is fixed), the default sigma
limits, and no prior adjustment; five series include its forecasts, and
two use an option that adopts its filter-selection formula. Over the
observed periods, the final components and the weights of the irregular
(6,468 values in 60 tables) agree within 1e-10, and the filter choices
are identical. Agreement outside this range is not claimed; the
documentation lists the known differences. At other periods,
X-13ARIMA-SEATS offers no reference.

Golden tests compare the package with the Fortran implementation. Both
follow the same design, so agreement shows that two programs carry out
the same calculation, not that the design is right. Eight synthetic
golden cases with periods 4, 5, 7, 12, and 24 are public; seven more use
data that are not redistributable. Continuous integration runs both
public comparisons on Linux and Windows with Python 3.10–3.14. The
golden results (101,921 values) are bit-identical on Windows and agree
within 1e-10, with identical discrete choices, on Linux, where 567
values of the two log-model cases differ (largest relative difference
2.7e-13). Other tests check the decomposition identity, the equivalence
of the API and file modes, and input validation.

# Research impact statement

An earlier version of the method implemented in `seasadj` was developed
for, and used in, published research: @Arita2022 applied it to daily
COVID-19 case counts from seven countries to separate day-of-week
reporting patterns from the underlying course of the epidemic. Until now
the method existed only as an unpublished Fortran research program, so
that analysis could not be reproduced or extended without access to the
author's environment; `seasadj` makes the method installable by anyone:
the `examples/` directory rebuilds that analysis for the paper's seven
countries from public data with `pip install seasadj` alone, and
documents where it necessarily departs from the published run. Building
on that use, the author extended the method with extreme-value treatment
generalized to arbitrary periods, additive and log-additive
decomposition modes, and trend bias correction after the log
transformation [@ThomsonOzaki2002], and in version 2 aligned the
calculation with X-13ARIMA-SEATS; `seasadj` makes these extensions
available to other researchers rather than leaving them in a private
research program.

# AI usage disclosure

`seasadj` was developed with substantial assistance from Anthropic's
Claude models. The models used, including through the Claude Code agent,
were Claude Opus 4.8, 5, 5.5, and 5.6, Claude Sonnet 4.6, 5, 5.5, and
5.6, and Claude Fable 5 and 5.2. AI assistance was used to revise the
Fortran implementation in 2026, including the calculation of version 2,
to port it to Python, to compare the results with X-13ARIMA-SEATS, to
write tests and documentation, and to draft and edit this paper.
OpenAI's ChatGPT (6.3 ASTRA) was used to repeat the comparison of
version 1.1.3 with X-13ARIMA-SEATS. The Fortran program used in
@Arita2022 predates this assistance. Some commits, pull-request merges,
and a release tag were made by the AI agent at the author's instruction.
The author reviewed, corrected, and verified all AI output, and made the
core design decisions: the method itself, its generalization of X-11 to
arbitrary periods, the division of labour with RegARIMA pre-adjustment,
and the scope of the package. Correctness does not rest on code review
alone. AI assistance was used for both the Fortran and the Python
versions, so their agreement is not independent evidence; the main
evidence is the comparison with X-13ARIMA-SEATS at periods 12 and 4
described above.

# Acknowledgements

This work received no external funding.

# Conflicts of interest

The author is employed by the Bank of Japan and developed `seasadj` in
a personal capacity. The views expressed are the author's own and do
not necessarily reflect those of the Bank of Japan. `seasadj` is
distributed under the AGPL-3.0-or-later, and the author also offers it
under separate commercial licences.

# References
