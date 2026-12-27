"""Step2/3 of the decomposition (port of 06_st2.f90 / step2_mod)."""

from .ftn import alloc, idiv, read_matrix
from .reg import SeasadjError


def fmt_ratio(val):
    """Text of a ratio in the console lines : the Fortran f7.2, which also
    holds 999.99 and writes NaN in this spelling."""
    if val != val:
        return f"{'NaN':>7s}"
    return f"{val:7.2f}"


def hmv_ave(max_t, num_x, x, h_term, hmv_x, h5_w, h7_w, h9_w, h13_w, h23_w):
    """Henderson moving average. hmv_x written in place. Returns hmv_xn."""
    # initialize of hmv_x and hmv_xn
    for i in range(1, num_x + 1):
        hmv_x[i] = 0.0

    hmv_xn = 0

    # read the file of h_term henderson moving average weight
    if h_term == 5:
        fname = h5_w
    elif h_term == 7:
        fname = h7_w
    elif h_term == 9:
        fname = h9_w
    elif h_term == 13:
        fname = h13_w
    elif h_term == 23:
        fname = h23_w
    w_hmv = read_matrix(fname, h_term, h_term)

    # estimate henderson moving average
    for i in range(1, num_x + 1):

        # initial edge period where is not enough data
        if i <= idiv(h_term + 1, 2):
            for j in range(1, h_term + 1):
                hmv_x[i] = x[j] * w_hmv[i][j] + hmv_x[i]
            hmv_xn += 1

        # end edge period where is not enough data
        elif i >= num_x - idiv(h_term + 1, 2) + 1:
            for j in range(1, h_term + 1):
                hmv_x[i] = x[num_x - h_term + j] * w_hmv[i - num_x + h_term][j] + hmv_x[i]
            hmv_xn += 1

        # period where is enough data to estimate normal weight
        else:
            row = idiv(h_term + 1, 2)
            for j in range(1, h_term + 1):
                hmv_x[i] = x[i - row + j] * w_hmv[row][j] + hmv_x[i]
            hmv_xn += 1

    return hmv_xn


def fix_trend(max_on, num_x, x):
    """Replace the values of the trend x[1..num_x] that are not positive
    (chktrn.f of X-13ARIMA-SEATS), in place. A Henderson filter has negative
    weights, so its result can be negative even for a positive series.

    From the first value to the last, each value that is not positive becomes
    the mean of the nearest positive values before and after it, or the only
    one there is. A value replaced earlier counts as positive. The value after
    it is searched for in the observed period (up to max_on) only.

    Returns the list of the positions replaced (1-based).
    """
    fixed = []

    for i in range(1, num_x + 1):
        if x[i] <= 0.0:
            before = i - 1
            while before >= 1 and not x[before] > 0.0:
                before -= 1
            after = i + 1
            while after <= max_on and not x[after] > 0.0:
                after += 1

            if before >= 1 and after <= max_on:
                x[i] = (x[after] + x[before]) / 2.0
            elif before >= 1:
                x[i] = x[before]
            elif after <= max_on:
                x[i] = x[after]
            else:
                raise SeasadjError(
                    "the estimated trend has no positive value in the observed"
                    " period, so the series cannot be adjusted with this model;"
                    " check the data for extreme outliers or level shifts")
            fixed.append(i)

    return fixed


def dev_dat(max_t, num_x, x, num_y, y, model, z):
    """Remove y from x (multiplicative: division, additive: subtraction).

    z written in place. Returns num_z.
    """
    num_z = 0

    num_l = min(num_x, num_y)

    if model == 0:
        for i in range(1, num_l + 1):
            z[i] = x[i] / y[i]
            num_z += 1
    else:
        for i in range(1, num_l + 1):
            z[i] = x[i] - y[i]
            num_z += 1

    return num_z


def det_het(max_t, max_on, term, part, trend_ma, ic_method, A_n, A,
            h5_w, h7_w, h9_w, h13_w, h23_w, model):
    """Determine the term of the henderson moving average.

    part     : 1, 2, 3 for the trend at the end of the first half of part B,
               C, D and 4 for the final trend
    trend_ma : 0 automatic (rule 2 when term is 4, otherwise rule 1),
               1 rule "9-13-23", 2 rule "5-7" (X-13ARIMA-SEATS's rules for
               monthly and quarterly series), or 5, 7, 9, 13, 23 to fix the
               term ; the ratio is then calculated by the automatic rule, for
               the diagnostics only
    ic_method: how the changes of the multiplicative model are measured,
               0 abs(x(i)/x(i-1) - 1), 1 abs(x(i) - x(i-1)) / x(i-1) as in
               X-13ARIMA-SEATS (vtc.f). Apart from rounding, they differ only
               where the preliminary trend is negative : the terms of 1 are
               negative there and can cancel others. No effect on the other
               models

    Returns (h_term, sum_ratio) and prints the Fortran console line.
    """
    c9_13 = 1.0   # criteria dividing  9-term and 13-term
    c13_23 = 3.5  # criteria dividing 13-term and 23-term
    c5_7 = 3.5    # criteria dividing  5-term and  7-term

    pr_T = alloc(max_t)  # preliminary trend estimated
    pr_I = alloc(max_t)  # preliminary irregular estimated

    # determine the rule
    if trend_ma == 1 or trend_ma == 2:
        rule = trend_ma
    elif term == 4:
        rule = 2
    else:
        rule = 1

    # initialize h_term (term of the preliminary trend)
    if rule == 1:
        h_term = 13
    else:
        h_term = 5
    sum_T = 0.0
    sum_I = 0.0

    # estimate preliminary trend by using h_term henderson moving average
    pr_T_n = hmv_ave(max_t, A_n, A, h_term, pr_T, h5_w, h7_w, h9_w, h13_w, h23_w)

    # estimate preliminary irregular estimated data
    pr_I_n = dev_dat(max_t, A_n, A, pr_T_n, pr_T, model, pr_I)

    # estimate sum of month-to-month percent change (multiplicative model) or
    # month-to-month difference (additive model) of pr_T and pr_I without sign
    # by using the data which isn't extended
    half = idiv(h_term - 1, 2)
    if model == 0 and ic_method == 1:
        for i in range(half + 2, max_on - half + 1):
            sum_T = sum_T + abs(pr_T[i] - pr_T[i - 1]) / pr_T[i - 1]
            sum_I = sum_I + abs(pr_I[i] - pr_I[i - 1]) / pr_I[i - 1]
    elif model == 0:
        for i in range(half + 2, max_on - half + 1):
            sum_T = sum_T + abs(pr_T[i] / pr_T[i - 1] - 1)
            sum_I = sum_I + abs(pr_I[i] / pr_I[i - 1] - 1)
    else:
        for i in range(half + 2, max_on - half + 1):
            sum_T = sum_T + abs(pr_T[i] - pr_T[i - 1])
            sum_I = sum_I + abs(pr_I[i] - pr_I[i - 1])

    # determine h_term by the ratio of sum_I/sum_T
    if sum_T == 0.0:
        # exactly the condition that used to end in ZeroDivisionError
        raise SeasadjError(
            "the series has no variation (its trend-cycle never changes), so"
            " the trend filter cannot be selected; seasonal adjustment needs"
            " a series that varies")

    if rule == 1:
        ratio = sum_I / sum_T
        if ratio < c9_13:
            h_term = 9
        elif ratio > c13_23:
            h_term = 23
        else:
            h_term = 13
        # 23 terms are not used in part B
        if part == 1 and h_term == 23:
            h_term = 13
    else:
        # the ratio of quarterly changes is put on the scale of monthly ones
        ratio = 3.0 * sum_I / sum_T
        # 7 terms are not used in part B
        if part != 1 and ratio >= c5_7:
            h_term = 7
        else:
            h_term = 5

    # case of the term is fixed
    if trend_ma >= 5:
        h_term = trend_ma

    print(f"{'h_term =':>11s}{h_term:3d}{'sum_I/sum_T =':>20s}{fmt_ratio(ratio)}")

    return (h_term, ratio)


def msr_w(n):
    """Weights of the irregular and of the seasonal factor in the global MSR,
    for n changes from cycle to cycle (n >= 4 ; X-13ARIMA-SEATS, fis.f).

    Returns (w_I, w_S).
    """
    if n == 4:
        return (1.01779, 1.55291)
    if n == 5:
        return (1.01383, 1.30095)
    return (n * 12.247449 / (73.239334 + (n - 6) * 12.247449),
            n * 1.732051 / (8.485281 + (n - 6) * 1.732051))


def glb_msr(max_t, term, ft_SI, fn_SI, SI, model):
    """Global moving seasonality ratio of SI[ft_SI..fn_SI], at least 5 cycles
    (X-13ARIMA-SEATS, vsfa.f).

    The seasonal factor of each cycle position is the average of 7 cycles,
    the series of the position being extended by the mean of its first / last
    3 values. Returns 999.99 where the seasonal factor doesn't move, or
    hardly.
    """
    no_ratio = 999.99

    ext = alloc(max_t + 6)  # SI of a cycle position, extended by 3 on each side
    pr_S = alloc(max_t)     # preliminary seasonal factor estimated
    pr_I = alloc(max_t)     # preliminary irregular estimated

    sum_I = 0.0
    sum_S = 0.0

    for i_pos in range(ft_SI, ft_SI + term):

        # number of values at this cycle position
        k = idiv(fn_SI - i_pos, term) + 1

        for i in range(1, k + 1):
            ext[i + 3] = SI[i_pos + (i - 1) * term]
        head = (ext[4] + ext[5] + ext[6]) / 3.0
        tail = (ext[k + 1] + ext[k + 2] + ext[k + 3]) / 3.0
        for i in range(1, 3 + 1):
            ext[i] = head
            ext[k + 3 + i] = tail

        for i in range(1, k + 1):
            ave = 0.0
            for j in range(0, 6 + 1):
                ave = ext[i + j] + ave
            pr_S[i] = ave / 7.0
            if model == 0:
                pr_I[i] = ext[i + 3] / pr_S[i]
            else:
                pr_I[i] = ext[i + 3] - pr_S[i]

        # sum of cycle-to-cycle percent changes (multiplicative model) or
        # cycle-to-cycle differences (additive model) without sign
        ch_I = 0.0
        ch_S = 0.0
        if model == 0:
            for i in range(2, k + 1):
                ch_I = abs(pr_I[i] - pr_I[i - 1]) / pr_I[i - 1] + ch_I
                ch_S = abs(pr_S[i] - pr_S[i - 1]) / pr_S[i - 1] + ch_S
            ch_I = ch_I * 100.0
            ch_S = ch_S * 100.0
        else:
            for i in range(2, k + 1):
                ch_I = abs(pr_I[i] - pr_I[i - 1]) + ch_I
                ch_S = abs(pr_S[i] - pr_S[i - 1]) + ch_S

        (w_I, w_S) = msr_w(k - 1)
        sum_I = ch_I * w_I + sum_I
        sum_S = ch_S * w_S + sum_S

    if sum_S == 0.0 or sum_I > 999.0 * sum_S:
        return no_ratio
    return sum_I / sum_S


def det_swm(max_t, term, ft_o, SI, max_on, weekday, model):
    """Determine the term of the weighted moving average in the Preliminary
    Seasonal Factor estimate (global MSR, as in X-13ARIMA-SEATS, sfmsr.f).

    The MSR is estimated from the complete cycles at the end of the observed
    period backward to ft_o. While it lies between two of the ranges below,
    the last cycle is dropped and everything is estimated again ; 3x5 is used
    when fewer than 5 cycles are left.

    Returns (swm_term, msr_ratio, count) and prints the Fortran console line.
    msr_ratio is the last MSR estimated (NaN if there is none) and count the
    number of times no term was determined.
    """
    c_AB = 2.5  # criteria separating A and B (up to c_AB: 3x3)
    c_BC = 3.5  # criteria separating B and C (under c_BC: buffer zone)
    c_CD = 5.5  # criteria separating C and D (up to c_CD: 3x5)
    c_DE = 6.5  # criteria separating D and E (under c_DE: buffer zone)
                #                             (from  c_DE: 3x9)

    swm_term = 0
    count = 0
    msr_ratio = float("nan")

    # determine the edge date (end of the last complete cycle)
    edge = max_on - weekday[max_on + 1] + 1

    while swm_term == 0 and edge - ft_o + 1 >= 5 * term:

        msr_ratio = glb_msr(max_t, term, ft_o, edge, SI, model)

        if msr_ratio <= c_AB:
            swm_term = 3
        elif c_BC <= msr_ratio <= c_CD:
            swm_term = 5
        elif msr_ratio >= c_DE:
            swm_term = 9
        else:
            count += 1
            edge = edge - term

    if swm_term == 0:
        swm_term = 5

    print(f"{'swm_term =':>11s}{swm_term:3d}{'G_MSR_I/G_MSR_S =':>20s}{fmt_ratio(msr_ratio)}"
          f"{'count    =':>12s}{count:3d}")

    return (swm_term, msr_ratio, count)
