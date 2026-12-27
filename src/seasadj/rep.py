"""Extreme SI ratio replacement, X-11 extreme value replacement
(port of 08_rep.f90 / rep_mod).

1) estimate a preliminary seasonal factor by a 3x(pwm_term) weighted
   moving average of the SI ratios and normalize it by a centered
   term-moving average ; what is left is the preliminary irregular
2) judge the irregular against its standard deviation over 5-cycle windows.
   The windows are cut at cycle position 1 (the calendar year of monthly
   data), so the position of the first observation matters ; an incomplete
   cycle at either end is added to the nearest 5 complete cycles.
   The first pass gives weight 0 to the values beyond sig_u standard
   deviations ; the second pass takes the standard deviation without them
   and assigns the weights : 1 within sig_l standard deviations, 0 beyond
   sig_u, linearly graduated between them
3) replace each SI ratio with weight < 1 by the weighted average of the
   ratio itself (with its weight) and the nearest full-weight ratios of
   the same cycle position (2 preceding and 2 following ones; when one
   side has fewer than 2, the missing ones are taken from the other side).
   With fewer than 4 full-weight ratios at the position, the replacement
   is the plain mean of all its ratios, extremes included

The steps are those of X-13ARIMA-SEATS (xtrm.f, replac.f).
"""

import math

from .ftn import alloc, idiv, imod
from .st1 import cen_ave
from .wma import wm_ave


def sigma_windows(ft_x, fn_x, term, pos1):
    """Windows of the moving standard deviation for x[ft_x..fn_x], as a list
    of (sigma from, sigma to, applied from, applied to).

    pos1 : cycle position (1..term) of index 1. Indices are shifted by
    pos1 - 1 so that position 1 falls on 1, 1 + term, 1 + 2 * term, ...
    """
    off = pos1 - 1
    kf = ft_x + off
    kl = fn_x + off
    c_first = idiv(kf - 1, term)            # cycle holding the first value
    c_last = idiv(kl - 1, term)             # cycle holding the last value
    full_first = idiv(kf + term - 2, term)  # first complete cycle
    full_last = idiv(kl, term) - 1          # last complete cycle

    # one window : fewer than 5 complete cycles, or exactly 5 cycles
    if full_last - full_first + 1 < 5 or c_last - c_first + 1 == 5:
        return [(ft_x, fn_x, ft_x, fn_x)]

    def lo(c):  # first value of cycle c
        return max(c * term + 1, kf) - off

    def hi(c):  # last value of cycle c
        return min((c + 1) * term, kl) - off

    # the first and the last window also cover the incomplete cycles, and
    # are applied to the first / last 3 cycles
    wins = [(ft_x, hi(full_first + 4), ft_x, hi(c_first + 2))]
    for c in range(c_first + 1, c_last - 4):
        wins.append((lo(c), hi(c + 4), lo(c + 2), hi(c + 2)))
    wins.append((lo(full_last - 4), fn_x, lo(c_last - 2), fn_x))
    return wins


def judge(irr, cen, ft_x, fn_x, term, pos1, sig_l, sig_u, w):
    """Weights of the irregular irr[ft_x..fn_x], whose deviation is measured
    from cen. w[ft_x..fn_x] is written in place.

    The weights are rewritten window by window within a pass, and the order
    matters : a value found extreme only in the second pass is marked -1, not
    0, so that the windows that follow still count it in their sigma.
    """
    wins = sigma_windows(ft_x, fn_x, term, pos1)

    for i in range(ft_x, fn_x + 1):
        w[i] = 1.0

    for i_pass in range(1, 2 + 1):
        for (jlo, jhi, ilo, ihi) in wins:

            # standard deviation of irr around cen (second pass : without the
            # values of weight 0)
            ss = 0.0
            cnt = 0
            for j in range(jlo, jhi + 1):
                if i_pass == 1 or w[j] != 0.0:
                    dev = irr[j] - cen
                    ss = dev * dev + ss
                    cnt += 1
            if cnt == 0:
                continue
            sig = math.sqrt(ss / float(cnt))
            if sig == 0.0:
                continue

            for i in range(ilo, ihi + 1):
                t = abs(irr[i] - cen) / sig
                if t <= sig_u:
                    if t > sig_l and i_pass == 2:
                        w[i] = (sig_u - t) / (sig_u - sig_l)
                elif i_pass == 1:
                    w[i] = 0.0
                elif w[i] > 0.0:
                    w[i] = -1.0

    for i in range(ft_x, fn_x + 1):
        if w[i] < 0.0:
            w[i] = 0.0


def replace(term, ft_x, fn_x, x, w, xr):
    """Replace the SI ratios x[ft_x..fn_x] with weight < 1. Only these elements
    of xr are written. Returns the number of replaced ratios."""
    bck = alloc(4)  # nearest full-weight SI ratios backward
    fwd = alloc(4)  # nearest full-weight SI ratios forward

    cnt_rep = 0

    for i in range(ft_x, fn_x + 1):
        if w[i] >= 1.0:
            continue

        # collect the nearest full-weight SI ratios of the same cycle position
        n_bck = 0
        j = i - term
        while j >= ft_x and n_bck < 4:
            if w[j] >= 1.0:
                n_bck += 1
                bck[n_bck] = x[j]
            j -= term

        n_fwd = 0
        j = i + term
        while j <= fn_x and n_fwd < 4:
            if w[j] >= 1.0:
                n_fwd += 1
                fwd[n_fwd] = x[j]
            j += term

        # use 2 ratios of each side; borrow from the other side when short
        use_b = min(n_bck, 2)
        use_f = min(n_fwd, 2)
        short = 4 - use_b - use_f
        if short > 0:
            use_f = use_f + min(n_fwd - use_f, short)
            short = 4 - use_b - use_f
        if short > 0:
            use_b = use_b + min(n_bck - use_b, short)

        # replace the SI ratio
        rep_sum = 0.0
        if use_b + use_f == 4:  # by the weighted average
            for j in range(1, use_b + 1):
                rep_sum = bck[j] + rep_sum
            for j in range(1, use_f + 1):
                rep_sum = fwd[j] + rep_sum
            xr[i] = (w[i] * x[i] + rep_sum) / (w[i] + 4.0)
        else:                   # by the mean of all ratios of the position
            cnt = 0
            for j in range(ft_x + imod(i - ft_x, term), fn_x + 1, term):
                rep_sum = x[j] + rep_sum
                cnt += 1
            xr[i] = rep_sum / float(cnt)
        cnt_rep += 1

    return cnt_rep


def rep_ext(max_t, term, pos1, ft_x, fn_x, x, rep_si, sig_l, sig_u, pwm_term,
            model, wm3_w, wm5_w, wm9_w, w, xr):
    """Replace extreme SI ratios. w and xr written in place.
    pos1 is the cycle position (1..term) of index 1.

    Returns (w_n, xr_n, cnt_rep, cnt_checked, printed) where printed tells
    whether the Fortran writes the "SI replaced" line (it returns before the
    print when rep_si = 0 or the series is too short).
    """
    # initialize : weights are 1 and SI ratios are unchanged
    for i in range(1, max_t + 1):
        w[i] = 1.0
        xr[i] = 0.0

    for i in range(1, fn_x + 1):
        xr[i] = x[i]

    w_n = fn_x
    xr_n = fn_x

    # case of the replacement is not used
    if rep_si == 0:
        return (w_n, xr_n, 0, 0, False)

    # case of the series is too short to estimate the preliminary seasonal factor
    # (prevented beforehand by check_inputs; defensive guard)
    if fn_x - ft_x + 1 < term * (pwm_term + 2):
        return (w_n, xr_n, 0, 0, False)

    ps = alloc(max_t)      # preliminary seasonal factor
    ma_ps = alloc(max_t)   # centered term-moving average of ps (for normalization)
    irr = alloc(max_t)     # preliminary irregular

    # -----------------------------------
    # 1) preliminary seasonal factor and preliminary irregular

    # estimate the preliminary seasonal factor
    wm_ave(max_t, term, ft_x, fn_x, x, pwm_term, ps, wm3_w, wm5_w, wm9_w)

    # centered term-moving average of ps
    cen_ave(term, ft_x, fn_x, ps, ma_ps)

    # estimate the preliminary irregular
    # (the deviation of irr is measured from cen : 1 in the multiplicative
    #  model since irr is a ratio, 0 in the additive model since irr is a
    #  difference)
    if model == 0:
        cen = 1.0
        for i in range(ft_x, fn_x + 1):
            irr[i] = x[i] * ma_ps[i] / ps[i]
    else:
        cen = 0.0
        for i in range(ft_x, fn_x + 1):
            irr[i] = x[i] - (ps[i] - ma_ps[i])

    # -----------------------------------
    # 2) assign a weight to each SI ratio

    judge(irr, cen, ft_x, fn_x, term, pos1, sig_l, sig_u, w)

    # -----------------------------------
    # 3) replace the SI ratios with weight < 1

    cnt_rep = replace(term, ft_x, fn_x, x, w, xr)

    cnt_checked = fn_x - ft_x + 1
    print(f"{'SI replaced =':>14s}{cnt_rep:5d}{'SI checked =':>21s}{cnt_checked:5d}")

    return (w_n, xr_n, cnt_rep, cnt_checked, True)
