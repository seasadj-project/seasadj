"""Step1 of the decomposition (port of 05_st1.f90 / step1_mod)."""

from .ftn import alloc, idiv, imod
from .wma import wm_ave


def mov_ave(max_t, num_x, x, term, ave_x):
    """Centered term-moving average (2 x term terms when term is even).

    ave_x is written in place. Returns ave_xn.
    """
    # initialize
    for i in range(1, num_x + 1):
        ave_x[i] = 0.0

    ave_xn = 0

    # case of term is odd number
    if imod(term, 2) == 1:
        half = idiv(term - 1, 2)
        for i in range(half + 1, num_x - half + 1):
            for j in range(-half, half + 1):
                ave_x[i] = x[i + j] + ave_x[i]
            ave_x[i] = ave_x[i] / float(term)
            ave_xn += 1

    # case of term is even number
    if imod(term, 2) == 0:
        half = idiv(term, 2)
        for i in range(half + 1, num_x - half + 1):
            for j in range(-half, half + 1):
                if abs(j) == half:  # case of edge
                    ave_x[i] = x[i + j] + ave_x[i]
                else:
                    ave_x[i] = 2 * x[i + j] + ave_x[i]
            ave_x[i] = ave_x[i] / float(term * 2)
            ave_xn += 1

    return ave_xn


def cen_ave(term, ft_x, fn_x, x, ave_x):
    """Centered term-moving average of x[ft_x..fn_x] used to normalize seasonal
    factors (2 x term terms when term is even). The half cycle at each end,
    where it cannot be calculated, repeats the first / last calculated value,
    as in X-13ARIMA-SEATS (vsfc.f).

    ave_x[ft_x..fn_x] is written in place ; at least term (odd) or term + 1
    (even) values are needed.
    """
    # case of term is odd number
    if imod(term, 2) == 1:
        half = idiv(term - 1, 2)
        for i in range(ft_x + half, fn_x - half + 1):
            ave_x[i] = 0.0
            for j in range(-half, half + 1):
                ave_x[i] = x[i + j] + ave_x[i]
            ave_x[i] = ave_x[i] / float(term)

    # case of term is even number
    else:
        half = idiv(term, 2)
        for i in range(ft_x + half, fn_x - half + 1):
            ave_x[i] = 0.0
            for j in range(-half, half + 1):
                if abs(j) == half:  # case of edge
                    ave_x[i] = x[i + j] + ave_x[i]
                else:
                    ave_x[i] = 2 * x[i + j] + ave_x[i]
            ave_x[i] = ave_x[i] / float(term * 2)

    # edge periods
    for i in range(ft_x, ft_x + half):
        ave_x[i] = ave_x[ft_x + half]
    for i in range(fn_x - half + 1, fn_x + 1):
        ave_x[i] = ave_x[fn_x - half]


def Ini_SI(max_t, term, adj_on, adj_o, TC1, model, SI1):
    """Initial SI estimate. SI1 written in place. Returns SI1_n."""
    # initialize
    for i in range(1, max_t + 1):
        SI1[i] = 0.0

    SI1_n = 0

    # case of term is odd number
    if imod(term, 2) == 1:
        half = idiv(term - 1, 2)
        for i in range(half + 1, adj_on - half + 1):
            if model == 0:
                SI1[i] = adj_o[i] / TC1[i]
            else:
                SI1[i] = adj_o[i] - TC1[i]
            SI1_n += 1

    # case of term is even number
    if imod(term, 2) == 0:
        half = idiv(term, 2)
        for i in range(half + 1, adj_on - half + 1):
            if model == 0:
                SI1[i] = adj_o[i] / TC1[i]
            else:
                SI1[i] = adj_o[i] - TC1[i]
            SI1_n += 1

    return SI1_n


def Ini_S(max_t, term, SI1, SI1_n, iwm_term, wm3_w, wm5_w, wm9_w, model,
          S1p, S1):
    """Initial seasonal factor, preliminary (S1p) and standardized (S1).

    Both are estimated and standardized during the periods SI1 exists ; the
    half cycle at each end, where SI1 doesn't exist, is a copy of the nearest
    cycle (as in X-13ARIMA-SEATS, forcst.f). S1 is not standardized again
    after the copy, and S1p is copied in the same way.

    S1p and S1 are written in place. Returns (S1p_n, S1_n).
    """
    ma_s = alloc(max_t)  # moving average of preliminary seasonal factor

    if imod(term, 2) == 1:
        half = idiv(term - 1, 2)
    else:
        half = idiv(term, 2)

    # periods SI1 exists
    ft_S = half + 1
    fn_S = half + SI1_n

    S1p_n = wm_ave(max_t, term, ft_S, fn_S, SI1, iwm_term, S1p,
                   wm3_w, wm5_w, wm9_w)
    cen_ave(term, ft_S, fn_S, S1p, ma_s)

    S1_n = 0
    for i in range(ft_S, fn_S + 1):
        if model == 0:
            S1[i] = S1p[i] / ma_s[i]
        else:
            S1[i] = S1p[i] - ma_s[i]
        S1_n += 1

    # periods SI1 doesn't exist
    for i in range(1, half + 1):
        S1p[i] = S1p[i + term]
        S1[i] = S1[i + term]
        S1p_n += 1
        S1_n += 1

    for i in range(fn_S + 1, fn_S + half + 1):
        S1p[i] = S1p[i - term]
        S1[i] = S1[i - term]
        S1p_n += 1
        S1_n += 1

    return (S1p_n, S1_n)


def std_sf(max_t, num_ps, ps, term, model, sf):
    """Standardize the preliminary seasonal factor. sf written in place.

    Returns num_sf.
    """
    ma_s = alloc(max_t)  # moving average of seasonal factor

    num_sf = 0

    # calculate moving average of seasonal factor
    cen_ave(term, 1, num_ps, ps, ma_s)

    # standardize seasonal factor
    for i in range(1, num_ps + 1):
        if model == 0:
            sf[i] = ps[i] / ma_s[i]
        else:
            sf[i] = ps[i] - ma_s[i]
        num_sf += 1

    return num_sf
