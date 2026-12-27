"""Seasonal weighted moving average (port of 04_wma.f90 / wma_mod)."""

from .ftn import idiv, read_matrix


def wm_ave(max_t, term, ft_x, fn_x, x, wm_term, wm_x, wm3_w, wm5_w, wm9_w):
    """3x(wm_term) seasonal weighted moving average of x[ft_x..fn_x].

    Each cycle position is smoothed separately, over the k values it has.
    The first rows of the weight table belong to the first values, the last
    rows to the last values and the central row to all those in between.

    A 3x9 needs up to 10 values near the ends. Where a position has 9 values
    or fewer, the points whose end weights are longer than that get the plain
    mean of all the values of the position, as in X-13ARIMA-SEATS (endsf.f).

    wm_x is written in place (the whole array is zeroed first, as in the
    Fortran). Returns wm_xn.
    """
    # initialize of wm_x and wm_xn
    for i in range(1, max_t + 1):
        wm_x[i] = 0.0

    wm_xn = 0

    # read the file of 3x(wm_term) weighted moving average weights
    if wm_term == 3:
        fname = wm3_w
    elif wm_term == 5:
        fname = wm5_w
    elif wm_term == 9:
        fname = wm9_w
    n_w = wm_term + 2
    w_wm = read_matrix(fname, n_w, n_w)
    half = idiv(wm_term + 1, 2)

    # -----------------------------------
    # estimate weighted moving average
    for i_pos in range(ft_x, min(ft_x + term - 1, fn_x) + 1):

        # number of values at this cycle position
        k = idiv(fn_x - i_pos, term) + 1

        for e in range(1, k + 1):
            i = i_pos + (e - 1) * term

            # case of too few values for the end weights of 3x9
            # (they cover the point itself, those outside it and 5 inside)
            if wm_term == 9 and min(e, k + 1 - e) + half > k:
                for m in range(1, k + 1):
                    wm_x[i] = x[i_pos + (m - 1) * term] + wm_x[i]
                wm_x[i] = wm_x[i] / float(k)
                wm_xn += 1
                continue

            # initial edge period where is not enough data
            if e <= half:
                row = e
            # end edge period where is not enough data
            elif e > k - half:
                row = n_w - (k - e)
            # period where is enough data to estimate normal weight
            else:
                row = half + 1

            # only the columns that have a weight (the others are 0 and may
            # lie outside the series)
            for j in range(max(1, row - half), min(n_w, row + half) + 1):
                wm_x[i] = x[i + (j - row) * term] * w_wm[row][j] + wm_x[i]
            wm_xn += 1

    return wm_xn
