"""Processing flow (port of 01_main.f90 / program seasonal_adj_main,
version 17.0, and 10_prt.f90)."""

from pathlib import Path
from types import SimpleNamespace

from . import var
from .ftn import alloc, ialloc, idiv, imod
from .reg import (read_para, read_data, check_total_length, det_hol, det_ao,
                  det_ls, check_inputs, adj_org, week, abort_run,
                  SeasadjError)
from .wma import wm_ave
from .st1 import mov_ave, Ini_SI, Ini_S, std_sf
from .st2 import hmv_ave, fix_trend, dev_dat, det_het, det_swm
from .rep import judge, rep_ext
from .trb import trb_cor, exp_dat
from .out import (output_data, output_summary, output_internal,
                  trend_warning)


def _first_half(part, max_t, term, pos1, iwm_term, trend_ma, ic_method, rep_si,
                sig_l, sig_u, model, max_on, n, x, weights):
    """First half of a part (1, 2, 3 for B, C, D) : from the series x[1..n] to
    its trend. model is 0 or 1 (the log model runs as 1 on the logs). Extreme
    SI ratios are replaced in part B only.

    Returns a SimpleNamespace of the series (TC, SI, w, SIr, Sp, S, A, T),
    their numbers of data, the decisions made and the positions of T that
    fix_trend replaced (fixed).
    """
    wm = (weights["wm3"], weights["wm5"], weights["wm9"])
    hw = (weights["h5"], weights["h7"], weights["h9"], weights["h13"],
          weights["h23"])

    TC = alloc(max_t)
    SI = alloc(max_t)
    Sp = alloc(max_t)
    S = alloc(max_t)
    A = alloc(max_t)
    T = alloc(max_t)

    # estimate the initial trend
    TC_n = mov_ave(max_t, n, x, term, TC)

    # estimate the initial SI
    SI_n = Ini_SI(max_t, term, n, x, TC, model, SI)

    if imod(term, 2) == 1:
        ft_SI = idiv(term - 1, 2) + 1
    else:
        ft_SI = idiv(term, 2) + 1

    # replace extreme SI ratios (X-11 extreme value replacement)
    if part == 1:
        w = alloc(max_t)
        SIr = alloc(max_t)
        (w_n, SIr_n, cnt, checked, printed) = rep_ext(
            max_t, term, pos1, ft_SI, ft_SI + SI_n - 1, SI, rep_si,
            sig_l, sig_u, iwm_term, model, *wm, w, SIr)
    else:
        w = None
        SIr = SI
        (w_n, SIr_n, cnt, checked, printed) = (0, 0, 0, 0, False)

    # estimate the preliminary seasonal factor and the seasonal factor
    (Sp_n, S_n) = Ini_S(max_t, term, SIr, SI_n, iwm_term, *wm, model, Sp, S)

    # estimate the seasonal adjustment
    A_n = dev_dat(max_t, n, x, S_n, S, model, A)

    # determine the term of henderson moving average and estimate the trend
    (h_term, ratio) = det_het(max_t, max_on, term, part, trend_ma, ic_method,
                              A_n, A, *hw, model)
    T_n = hmv_ave(max_t, A_n, A, h_term, T, *hw)

    # replace the values of the trend that are not positive
    fixed = []
    if model == 0:
        fixed = fix_trend(max_on, T_n, T)

    return SimpleNamespace(
        ft_SI=ft_SI, TC=TC, TC_n=TC_n, SI=SI, SI_n=SI_n, w=w, w_n=w_n,
        SIr=SIr, SIr_n=SIr_n, cnt=cnt, checked=checked, printed=printed,
        Sp=Sp, Sp_n=Sp_n, S=S, S_n=S_n, A=A, A_n=A_n, T=T, T_n=T_n,
        h_term=h_term, ratio=ratio, fixed=fixed)


def _second_half(max_t, term, pos1, ft_o, rep_si, sig_l, sig_u, model, n,
                 adj_o, SI, T, weights):
    """Second half of part B or C : from the SI ratios and the trend T to the
    input of the next part, adj_o without the extreme values of the irregular.
    The seasonal factor and the irregular are taken from adj_o, the original
    series, in both parts.

    Returns a SimpleNamespace of the series (S, A, I, w, X) and the numbers of
    weights below 1 and of weights in all (0, 0 when rep_si = 0).
    """
    Sp = alloc(max_t)
    S = alloc(max_t)
    A = alloc(max_t)
    irr = alloc(max_t)
    w = alloc(max_t, 1.0)
    X = alloc(max_t)

    # estimate the seasonal factor by the 3x(rwm_term) moving average
    wm_ave(max_t, term, ft_o, n, SI, var.rwm_term, Sp,
           weights["wm3"], weights["wm5"], weights["wm9"])
    std_sf(max_t, n, Sp, term, model, S)

    # estimate the seasonal adjustment and the irregular
    dev_dat(max_t, n, adj_o, n, S, model, A)
    dev_dat(max_t, n, A, n, T, model, irr)

    # assign a weight to each irregular
    cnt = 0
    checked = 0
    if rep_si == 1:
        if model == 0:
            cen = 1.0
        else:
            cen = 0.0
        judge(irr, cen, ft_o, n, term, pos1, sig_l, sig_u, w)
        for i in range(ft_o, n + 1):
            if w[i] < 1.0:
                cnt += 1
            checked += 1
        print(f"{'I extremes =':>14s}{cnt:5d}{'I checked =':>21s}{checked:5d}")

    # remove the extreme component from the original series ; where the weight
    # is 1 there is none, and the original value is kept as it is
    for i in range(1, n + 1):
        if w[i] >= 1.0:
            X[i] = adj_o[i]
        elif model == 0:
            ext = irr[i] / (1.0 + w[i] * (irr[i] - 1.0))
            X[i] = adj_o[i] / ext
        else:
            ext = irr[i] * (1.0 - w[i])
            X[i] = adj_o[i] - ext

    return SimpleNamespace(S=S, A=A, I=irr, w=w, X=X, cnt=cnt, checked=checked)


def _pipeline(max_t, term, iwm_term, ft_o, rep_si, sig_l, sig_u, model,
              forecasting, ini_o_day, max_on, lead_on, o, lead_o,
              hol_eff, hol_eff_n, ao_eff, ao_eff_n, ls_eff, ls_eff_n,
              trend_ma, ic_method, weights):
    """The decomposition core (check_inputs onward), on already-determined
    1-based input series. Shared verbatim by run() (file mode) and
    api.decompose() (in-memory mode) so both modes execute the exact same
    numeric code; only the surrounding I/O differs.

    hol_eff/ao_eff/ls_eff must already be fully determined (by det_hol/
    det_ao/det_ls or their *_core equivalents) before calling this, i.e. they
    must cover the forecast period (max_on + lead_on) as well.

    The procedure runs three times, as in X-13ARIMA-SEATS (x11pt1.f to
    x11pt3.f). Part B works on the prior-adjusted series adj_o, part C on C1
    and part D on D1, which are adj_o without the extreme values of the
    irregular found at the end of parts B and C. TC1 ... SI2r are the series
    of part B ; S2p, S2, A2, TC3 and I3 are the final ones.

    trend_ma is the code of parameter N and ic_method that of the I/C ratio
    (see st2.det_het).
    weights is a dict of the 8 weight file paths: wm3/wm5/wm9 (3x3/3x5/3x9
    moving average) and h5/h7/h9/h13/h23 (Henderson moving average).

    Returns a SimpleNamespace with every output series (1-based, as computed)
    and every diagnostic value, for the caller to write out and/or convert.
    """
    rwm_term = var.rwm_term
    pad_val = var.pad_val

    # the log model (2) log-transforms the adjusted data (adj_org) and runs
    # the additive pipeline on it ; the results are transformed back to the
    # original scale with the trend bias correction before the output
    wk_model = model
    if model == 2:
        wk_model = 1

    bias_sig = 0.0  # estimated in trb_cor (log model only)

    weekday = ialloc(max_t + 1)  # +1: det_swm reads weekday[max_on + 1]
    adj_o = alloc(max_t)
    SI2 = alloc(max_t)
    w2 = alloc(max_t)
    SI2r = alloc(max_t)
    SIc = alloc(max_t)
    SI3 = alloc(max_t)
    S2p = alloc(max_t)
    S2 = alloc(max_t)
    A2 = alloc(max_t)
    D1s = alloc(max_t)
    TC3 = alloc(max_t)
    I3 = alloc(max_t)

    # check consistency of input data
    check_inputs(max_t, term, iwm_term, forecasting, max_on, lead_on, o, lead_o,
                 hol_eff, hol_eff_n, ao_eff, ao_eff_n, ls_eff, ls_eff_n,
                 rep_si, rwm_term, model)

    # adjust original data
    adj_on = adj_org(max_t, o, lead_o, max_on, lead_on, hol_eff, ao_eff,
                     ls_eff, model, adj_o)

    # determine weekday of each days
    week(max_t, weekday, term, ini_o_day, max_on, lead_on)

    # paths of the weight files
    wm = (weights["wm3"], weights["wm5"], weights["wm9"])
    hw = (weights["h5"], weights["h7"], weights["h9"], weights["h13"],
          weights["h23"])

    # ----------------------------------------------------------------------
    # Part B

    # estimate the trend from the prior-adjusted series
    b = _first_half(1, max_t, term, ini_o_day, iwm_term, trend_ma, ic_method,
                    rep_si, sig_l, sig_u, wk_model, max_on, adj_on, adj_o, weights)

    # estimate the intermediate SI and replace the extreme ones
    SI2_n = dev_dat(max_t, adj_on, adj_o, b.T_n, b.T, wk_model, SI2)
    (w2_n, SI2r_n, rep2_cnt, rep2_checked, rep2_printed) = rep_ext(
        max_t, term, ini_o_day, ft_o, SI2_n, SI2, rep_si, sig_l, sig_u,
        rwm_term, wk_model, *wm, w2, SI2r)

    # remove the extreme values of the irregular from the original series
    b2 = _second_half(max_t, term, ini_o_day, ft_o, rep_si, sig_l, sig_u,
                      wk_model, adj_on, adj_o, SI2r, b.T, weights)
    C1 = b2.X

    # ----------------------------------------------------------------------
    # Part C

    c = _first_half(2, max_t, term, ini_o_day, iwm_term, trend_ma, ic_method,
                    rep_si, sig_l, sig_u, wk_model, max_on, adj_on, C1, weights)
    dev_dat(max_t, adj_on, C1, c.T_n, c.T, wk_model, SIc)
    c2 = _second_half(max_t, term, ini_o_day, ft_o, rep_si, sig_l, sig_u,
                      wk_model, adj_on, adj_o, SIc, c.T, weights)
    D1 = c2.X

    # ----------------------------------------------------------------------
    # Part D

    d = _first_half(3, max_t, term, ini_o_day, iwm_term, trend_ma, ic_method,
                    rep_si, sig_l, sig_u, wk_model, max_on, adj_on, D1, weights)
    SI3_n = dev_dat(max_t, adj_on, D1, d.T_n, d.T, wk_model, SI3)

    # estimate the final seasonal factor
    (swm_term, msr_ratio, msr_count) = det_swm(max_t, term, ft_o, SI3,
                                               max_on, weekday, wk_model)
    S2p_n = wm_ave(max_t, term, ft_o, SI3_n, SI3, swm_term, S2p, *wm)
    S2_n = std_sf(max_t, S2p_n, S2p, term, wk_model, S2)

    # estimate the final seasonal adjustment, from the original series
    A2_n = dev_dat(max_t, adj_on, adj_o, S2_n, S2, wk_model, A2)

    # estimate the final trend, from D1
    D1s_n = dev_dat(max_t, adj_on, D1, S2_n, S2, wk_model, D1s)
    (fh_term, fh_ratio) = det_het(max_t, max_on, term, 4, trend_ma, ic_method,
                                  D1s_n, D1s, *hw, wk_model)
    TC3_n = hmv_ave(max_t, D1s_n, D1s, fh_term, TC3, *hw)

    # replace the values that are not positive (the log model : after the
    # trend bias correction below)
    fixed_TC3 = []
    if model == 0:
        fixed_TC3 = fix_trend(max_on, TC3_n, TC3)

    # estimate the final irregular
    I3_n = dev_dat(max_t, A2_n, A2, TC3_n, TC3, wk_model, I3)

    # series of part B under the names of the output
    (TC1, SI1, w1, SI1r, S1p, S1, A1, TC2) = (b.TC, b.SI, b.w, b.SIr, b.Sp,
                                              b.S, b.A, b.T)
    ft_SI1 = b.ft_SI
    SI1_n = b.SI_n

    # ----------------------------------------------------------------------
    # post-processing

    # in the additive model, pad the series edges (where no valid data exists)
    # of TC1/SI1/SI1r with pad_val : 0 cannot mark "no data" there since a
    # valid additive SI is itself around 0 (the multiplicative model keeps
    # the 0-padding)
    if model == 1:
        for i in range(1, ft_SI1 - 1 + 1):
            TC1[i] = pad_val
            SI1[i] = pad_val
            SI1r[i] = pad_val
        for i in range(ft_SI1 + SI1_n, adj_on + 1):
            TC1[i] = pad_val
            SI1[i] = pad_val
            SI1r[i] = pad_val

    # in the log model, transform the results back to the original scale
    if model == 2:

        # trend bias correction (Thomson & Ozaki 2002) : it needs the
        # log-domain S2 / TC3 and the irregular of part C, so it runs before
        # the back-transform ; TC3 leaves trb_cor bias-corrected and in the
        # original scale
        bias_sig = trb_cor(max_t, term, adj_on, S2, c2.I, TC3, hw)

        # its smoothed seasonal factors can be negative, and the trend with
        # them ; replace these values before the final irregular is redefined
        fixed_TC3 = fix_trend(max_on, TC3_n, TC3)

        # back-transform of the other series (element-wise exp)
        exp_dat(max_t, adj_on, adj_o)
        exp_dat(max_t, adj_on, TC1)
        exp_dat(max_t, adj_on, SI1)
        exp_dat(max_t, adj_on, SI1r)
        exp_dat(max_t, b.Sp_n, S1p)
        exp_dat(max_t, b.S_n, S1)
        exp_dat(max_t, b.A_n, A1)
        exp_dat(max_t, b.T_n, TC2)
        exp_dat(max_t, SI2_n, SI2)
        exp_dat(max_t, SI2r_n, SI2r)
        exp_dat(max_t, adj_on, C1)
        exp_dat(max_t, adj_on, D1)
        exp_dat(max_t, SI3_n, SI3)
        exp_dat(max_t, S2p_n, S2p)
        exp_dat(max_t, S2_n, S2)
        exp_dat(max_t, A2_n, A2)

        # the series edges of TC1/SI1/SI1r (where no valid data exists) keep
        # the multiplicative-style 0-padding (exp turned the edge 0s into 1s)
        for i in range(1, ft_SI1 - 1 + 1):
            TC1[i] = 0.0
            SI1[i] = 0.0
            SI1r[i] = 0.0
        for i in range(ft_SI1 + SI1_n, adj_on + 1):
            TC1[i] = 0.0
            SI1[i] = 0.0
            SI1r[i] = 0.0

        # the final irregular is redefined as A2 / TC3 (as the X-13 table D13
        # = D11/D12) so that the identity adj_o = TC3 * S2 * I3 still holds
        # after the trend bias correction
        for i in range(1, I3_n + 1):
            I3[i] = A2[i] / TC3[i]

    return SimpleNamespace(
        adj_on=adj_on, adj_o=adj_o,
        weekday=weekday,
        TC1=TC1, TC1_n=b.TC_n,
        SI1=SI1, SI1_n=SI1_n,
        w1=w1, w1_n=b.w_n,
        SI1r=SI1r, SI1r_n=b.SIr_n,
        S1p=S1p, S1p_n=b.Sp_n,
        S1=S1, S1_n=b.S_n,
        A1=A1, A1_n=b.A_n,
        TC2=TC2, TC2_n=b.T_n,
        SI2=SI2, SI2_n=SI2_n,
        w2=w2, w2_n=w2_n,
        SI2r=SI2r, SI2r_n=SI2r_n,
        wIb=b2.w, wIb_n=adj_on,
        C1=C1, C1_n=adj_on,
        wIc=c2.w, wIc_n=adj_on,
        D1=D1, D1_n=adj_on,
        SI3=SI3, SI3_n=SI3_n,
        S2p=S2p, S2p_n=S2p_n,
        S2=S2, S2_n=S2_n,
        A2=A2, A2_n=A2_n,
        TC3=TC3, TC3_n=TC3_n,
        I3=I3, I3_n=I3_n,
        ft_SI1=ft_SI1,
        ih_term=b.h_term, ih_ratio=b.ratio,
        fh_term=fh_term, fh_ratio=fh_ratio,
        h_terms_all=[b.h_term, c.h_term, d.h_term, fh_term],
        sum_ratios_all=[b.ratio, c.ratio, d.ratio, fh_ratio],
        swm_term=swm_term, msr_ratio=msr_ratio, msr_count=msr_count,
        rep1_cnt=b.cnt, rep1_checked=b.checked, rep1_printed=b.printed,
        rep2_cnt=rep2_cnt, rep2_checked=rep2_checked, rep2_printed=rep2_printed,
        irregular_extremes=([(b2.cnt, b2.checked), (c2.cnt, c2.checked)]
                            if rep_si == 1 else []),
        bias_sig=bias_sig,
        # (table, positions) of the trend values replaced, under the names of
        # the X-11 tables ; empty when there are none
        trend_fixed=[(tbl, pos) for (tbl, pos) in
                     (("B7", b.fixed), ("C7", c.fixed), ("D7", d.fixed),
                      ("D12", fixed_TC3)) if pos],
    )


def _weight_paths():
    """Paths of the 8 weight files bundled in the package."""
    bundled = Path(var.bundled_para_dir())
    paths = {}
    for key, rel in (("wm3", var.wm3_w), ("wm5", var.wm5_w), ("wm9", var.wm9_w),
                     ("h5", var.h5_w), ("h7", var.h7_w), ("h9", var.h9_w),
                     ("h13", var.h13_w), ("h23", var.h23_w)):
        path = bundled / Path(rel).name
        if not path.is_file():
            abort_run(f"weight file not found: {path}; reinstall seasadj")
        paths[key] = str(path)
    return paths


def run(workdir="."):
    """Run the whole decomposition in the given working directory, which must
    hold in_data/ (as for the Fortran executable). The weight tables are those
    bundled in the package; a para/ in the working directory is ignored.
    Writes out_data/ and returns a dict of the internal values (for tests and
    callers).

    On invalid input, prints one "ERROR: ..." line to standard output (as the
    Fortran program does) and raises SeasadjError."""
    try:
        return _run(workdir)
    except SeasadjError as e:
        print(f"ERROR: {e}")
        raise


def _run(workdir):
    wd = Path(workdir)

    def p(rel):
        return str(wd / rel)

    for rel in (var.f_inp, var.f_org):
        if not (wd / rel).is_file():
            abort_run(f"required input file not found: {wd / rel}. The working"
                      f" directory must contain in_data/ ({var.f_inp} and"
                      f" {var.f_org} are required)."
                      " See docs/file-formats.md")

    (wd / "out_data").mkdir(parents=True, exist_ok=True)

    max_t = var.max_t

    # ----------------------------------------------------------------------
    # read 15 parameters from i00_inp.dat (the last two can be left out)
    (ini_o_day, forecasting, reg_hol, hol_reg_p, reg_ao, reg_ls,
     term, iwm_term, ft_o, rep_si, sig_l, sig_u, model,
     trend_ma, ic_method) = read_para(p(var.f_inp))

    # ----------------------------------------------------------------------
    # Preparing data for applying to X-11 methodology

    o = alloc(max_t)
    lead_o = alloc(max_t)
    hol_eff = alloc(max_t)
    ao_eff = alloc(max_t)
    ls_eff = alloc(max_t)

    # read original data
    max_on = read_data(p(var.f_org), max_t, o)

    # extend original data by X-13 forecasting data
    if forecasting == 1:
        lead_on = read_data(p(var.f_fct), max_t, lead_o)
    else:
        lead_on = 0

    check_total_length(max_t, max_on, lead_on)

    # determine holiday, outlier and levelshift effects
    hol_eff_n = det_hol(reg_hol, p(var.f_eff_hol), p(var.f_reg_hol), max_t,
                        hol_reg_p, max_on, lead_on, model, hol_eff)
    ao_eff_n = det_ao(reg_ao, p(var.f_eff_ao), max_t, max_on, lead_on, model, ao_eff)
    ls_eff_n = det_ls(reg_ls, p(var.f_eff_ls), max_t, max_on, lead_on, model, ls_eff)

    # paths of the weight files
    weights = _weight_paths()

    r = _pipeline(max_t, term, iwm_term, ft_o, rep_si, sig_l, sig_u, model,
                  forecasting, ini_o_day, max_on, lead_on, o, lead_o,
                  hol_eff, hol_eff_n, ao_eff, ao_eff_n, ls_eff, ls_eff_n,
                  trend_ma, ic_method, weights)

    # tell the user about the values of the trend that were replaced
    for line in trend_warning(r.trend_fixed, True):
        print(f"WARNING: {line}")

    # ----------------------------------------------------------------------
    # output files
    output_summary(p(var.o_sum), r.A2_n, term, r.weekday, o, r.TC3, r.S2, r.I3,
                   r.A2, hol_eff, ao_eff, ls_eff)
    output_data(p(var.o_org), o, max_on)
    output_data(p(var.o_adj), r.adj_o, r.adj_on)
    output_data(p(var.o_tc1), r.TC1, r.adj_on)     # there are no edge data in TC1
    output_data(p(var.o_SI1), r.SI1, r.adj_on)     # there are no edge data in SI1
    output_data(p(var.o_w1), r.w1, r.adj_on)       # weights are 1 where no SI1 data exists
    output_data(p(var.o_SI1r), r.SI1r, r.adj_on)   # there are no edge data in SI1r
    output_data(p(var.o_S1p), r.S1p, r.S1p_n)
    output_data(p(var.o_S1), r.S1, r.S1_n)
    output_data(p(var.o_A1), r.A1, r.A1_n)
    output_data(p(var.o_TC2), r.TC2, r.TC2_n)
    output_data(p(var.o_SI2), r.SI2, r.SI2_n)
    output_data(p(var.o_w2), r.w2, r.w2_n)
    output_data(p(var.o_SI2r), r.SI2r, r.SI2r_n)
    output_data(p(var.o_S2p), r.S2p, r.S2p_n)
    output_data(p(var.o_S2), r.S2, r.S2_n)
    output_data(p(var.o_A2), r.A2, r.A2_n)
    output_data(p(var.o_TC3), r.TC3, r.TC3_n)
    output_data(p(var.o_I3), r.I3, r.I3_n)
    output_data(p(var.o_wIb), r.wIb, r.wIb_n)
    output_data(p(var.o_C1), r.C1, r.C1_n)
    output_data(p(var.o_wIc), r.wIc, r.wIc_n)
    output_data(p(var.o_D1), r.D1, r.D1_n)
    output_data(p(var.o_SI3), r.SI3, r.SI3_n)

    output_internal(p(var.o_int),
                    ini_o_day, hol_reg_p, term, r.ih_term, r.fh_term, iwm_term,
                    r.swm_term, model, rep_si, sig_l, sig_u, r.bias_sig,
                    max_on, lead_on, hol_eff_n, ao_eff_n, ls_eff_n, r.adj_on,
                    r.TC1_n, r.SI1_n, r.S1p_n, r.S1_n, r.A1_n, r.TC2_n, r.SI2_n,
                    r.S2p_n, r.S2_n, r.A2_n, r.TC3_n, r.I3_n, r.w1_n, r.SI1r_n,
                    r.w2_n, r.SI2r_n,
                    trend_ma, r.h_terms_all[1], r.h_terms_all[2], r.wIb_n,
                    r.C1_n, r.wIc_n, r.D1_n, r.SI3_n, ic_method)

    return {
        "params": {
            "ini_o_day": ini_o_day, "forecasting": forecasting,
            "reg_hol": reg_hol, "hol_reg_p": hol_reg_p, "reg_ao": reg_ao,
            "reg_ls": reg_ls, "term": term, "iwm_term": iwm_term,
            "ft_o": ft_o, "rep_si": rep_si, "sig_l": sig_l, "sig_u": sig_u,
            "model": model, "trend_ma": trend_ma, "ic_method": ic_method,
        },
        # console-level discrete decisions (exact-match targets)
        "si_replaced": ([(r.rep1_cnt, r.rep1_checked), (r.rep2_cnt, r.rep2_checked)]
                        if r.rep1_printed or r.rep2_printed else []),
        "h_terms": [r.ih_term, r.fh_term],
        "sum_ratios": [r.ih_ratio, r.fh_ratio],
        # the same for all four trends (parts B, C, D and the final one)
        "h_terms_all": r.h_terms_all,
        "sum_ratios_all": r.sum_ratios_all,
        "irregular_extremes": r.irregular_extremes,
        "swm_term": r.swm_term,
        "msr_ratio": r.msr_ratio,
        "msr_count": r.msr_count,
        "bias_sig": r.bias_sig,
        # (table, 1-based positions) of the trend values replaced
        "trend_fixed": r.trend_fixed,
        # series lengths
        "n": {
            "max_on": max_on, "lead_on": lead_on, "hol_eff_n": hol_eff_n,
            "ao_eff_n": ao_eff_n, "ls_eff_n": ls_eff_n, "adj_on": r.adj_on,
            "TC1_n": r.TC1_n, "SI1_n": r.SI1_n, "S1p_n": r.S1p_n, "S1_n": r.S1_n,
            "A1_n": r.A1_n, "TC2_n": r.TC2_n, "SI2_n": r.SI2_n, "S2p_n": r.S2p_n,
            "S2_n": r.S2_n, "A2_n": r.A2_n, "TC3_n": r.TC3_n, "I3_n": r.I3_n,
            "w1_n": r.w1_n, "SI1r_n": r.SI1r_n, "w2_n": r.w2_n, "SI2r_n": r.SI2r_n,
            "wIb_n": r.wIb_n, "C1_n": r.C1_n, "wIc_n": r.wIc_n, "D1_n": r.D1_n,
            "SI3_n": r.SI3_n,
        },
        "ft_SI1": r.ft_SI1,
    }
