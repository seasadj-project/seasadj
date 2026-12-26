"""Trend bias correction of the log model and back-transform
(port of 09_trb.f90 / trb_mod)."""

import math

from .ftn import alloc
from .st2 import hmv_ave


def hend_w(hw):
    """Symmetric henderson moving average weights of 2*hw+1 terms by the
    closed-form formula (Ladiray & Quenneville (2001), eq. 3.3):

      w(j) = 315 [(n-1)^2 - j^2] [n^2 - j^2] [(n+1)^2 - j^2] [3n^2 - 16 - 11j^2]
             / [ 8 n (n^2-1) (4n^2-1) (4n^2-9) (4n^2-25) ]      n = hw + 2

    Returns a list w of length 2*hw+1 where w[j + hw] is the Fortran w(j)
    for j = -hw..hw.
    """
    w = [0.0] * (2 * hw + 1)
    rn = float(hw + 2)
    rn2 = rn * rn
    den = (8.0 * rn * (rn2 - 1.0) * (4.0 * rn2 - 1.0)
           * (4.0 * rn2 - 9.0) * (4.0 * rn2 - 25.0))

    for j in range(-hw, hw + 1):
        rj = float(j * j)
        w[j + hw] = (315.0 * ((rn - 1.0) * (rn - 1.0) - rj) * (rn2 - rj)
                     * ((rn + 1.0) * (rn + 1.0) - rj)
                     * (3.0 * rn2 - 16.0 - 11.0 * rj) / den)
    return w


def hend_e(hw, w, k, ic):
    """Weights of the k-term end filter (hw < k < 2*hw+1) that belongs to the
    symmetric henderson weights w of 2*hw+1 terms, for an assumed I/C ratio ic
    (X-13ARIMA-SEATS, hndend.f).

    Returns a 1-based list e : e[1] is the weight of the innermost value and
    e[k] that of the value at the end of the series.
    """
    e = alloc(k)
    rk = float(k)
    mid = (rk + 1.0) / 2.0
    r = 4.0 / (ic * ic * math.pi)

    # the weights that fall outside the series, and their moment
    u1 = 0.0
    u2 = 0.0
    for j in range(k + 1, 2 * hw + 1 + 1):
        u1 = w[j - 1] + u1
        u2 = (float(j) - mid) * w[j - 1] + u2

    den = 1.0 + rk * (rk - 1.0) * (rk + 1.0) / 12.0 * r
    for j in range(1, k + 1):
        e[j] = w[j - 1] + u1 / rk + u2 * ((float(j) - mid) * r) / den
    return e


def trb_cor(max_t, term, num_x, S2, irr, TC3, h_w):
    """Thomson & Ozaki (2002) trend bias correction of the log model and
    back-transform of the final trend (trbias.f of X-13ARIMA-SEATS):

      sig   = exp( sum(irr^2) / (2 n) )  over all the data, forecasts included
      hs(i) = smoothing of exp(S2_log) by the (2*term-1)-term henderson filter,
              whose end weights assume an I/C ratio of 4.5
      TC3   = exp(TC3_log) * sig * hs

    irr is the log-domain irregular of part C. The 7-term filter (term = 4) is
    the one of the trend, with its own end weights (h_w : paths of the
    henderson weight files). TC3 is updated in place (log domain in, original
    scale out). Returns sig.
    """
    ic_end = 4.5  # I/C ratio assumed by the end weights

    # bias correction constant from the log-domain irregular
    ss = 0.0
    for i in range(1, num_x + 1):
        ss = irr[i] * irr[i] + ss
    sig = math.exp(ss / (2.0 * float(num_x)))

    # seasonal factors back to the original scale before smoothing
    es2 = alloc(max_t)
    for i in range(1, num_x + 1):
        es2[i] = math.exp(S2[i])

    # smoothed seasonal factors
    hs = alloc(max_t)
    if term == 4:
        hmv_ave(max_t, num_x, es2, 7, hs, *h_w)
    else:
        hw = term - 1
        w = hend_w(hw)

        # period where the full window fits
        for i in range(hw + 1, num_x - hw + 1):
            for j in range(-hw, hw + 1):
                hs[i] = es2[i + j] * w[j + hw] + hs[i]

        # edge periods
        for i in range(1, hw + 1):
            k = hw + i
            e = hend_e(hw, w, k, ic_end)
            for j in range(1, k + 1):
                hs[i] = es2[j] * e[k + 1 - j] + hs[i]
                hs[num_x + 1 - i] = es2[num_x + 1 - j] * e[k + 1 - j] + hs[num_x + 1 - i]

    # corrected trend
    for i in range(1, num_x + 1):
        TC3[i] = math.exp(TC3[i]) * sig * hs[i]

    print(f"{'trend bias corr : sig =':>28s}{sig:8.5f}")

    return sig


def exp_dat(max_t, num_x, x):
    """Transform a series back to the original scale (element-wise exp),
    in place."""
    for i in range(1, num_x + 1):
        x[i] = math.exp(x[i])
