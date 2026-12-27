import numpy as np
from scipy.signal import find_peaks, lfilter

from mytrading.indicators import compute_bbi


def j_values(close, high, low):
    lows = np.minimum.accumulate(low[:8])
    highs = np.maximum.accumulate(high[:8])
    lows = np.r_[lows, np.lib.stride_tricks.sliding_window_view(low, 9).min(axis=1)]
    highs = np.r_[highs, np.lib.stride_tricks.sliding_window_view(high, 9).max(axis=1)]
    rsv = (close - lows) / (highs - lows + 1e-9) * 100
    rsv[0] = 150
    k = lfilter([1 / 3], [1, -2 / 3], rsv)
    k[0] = 150
    d = lfilter([1 / 3], [1, -2 / 3], k)
    k[0] = 50
    return 3 * k - 2 * d


def pit_bonus(close, high, low, tops):
    peaks = find_peaks(tops, distance=6, prominence=.5)[0]
    if len(peaks) < 2:
        return 0.
    end = peaks[-1]
    for i in range(len(peaks) - 2, -1, -1):
        p = peaks[i]
        if tops[end] <= tops[p] or (tops[peaks[i + 1:-1]] >= tops[p]).any():
            continue
        pit = close[p + 1:end].min()
        if tops[p] <= pit * 1.02:
            continue
        dist = abs(close[-1] / close[p] - 1)
        if dist > .03:
            return 0.
        j = j_values(close, high, low)
        if j[-1] >= -5 and j[-1] > np.quantile(j[-90:], .1):
            return 0.
        return .05 * ((1 - dist / .03) * 20 + min(20, (tops[p] / pit - 1) * 100)
                      + min(20, max(-j[-1], 0)))
    return 0.


def bias(close, span):
    a = 2 / (1 + span)
    return lfilter([a], [1, a - 1], close, zi=[(1 - a) * close[0]])[0][-1]


def ranker(bars):
    close, high, low, op = bars[["close", "high", "low", "open"]].to_numpy().T
    tops = np.maximum(close, op)
    bbi = compute_bbi(bars).to_numpy()

    def score(i):
        last = slice(i - 79, i + 1)
        extra = slice(i - 109, i + 1)
        j = j_values(close[last], high[last], low[last])[-1]
        dif = bias(close[last], 12) - bias(close[last], 26)
        risk = close[i] - (low[i] - .05)
        rr = (high[i - 60:i].max() - close[i]) / risk if risk > 0 else 0
        near = 1 - abs(close[i] / bbi[i] - 1)
        # 仅对已命中线生命周期的候选打分；短窗重算 J 值仍需单独检查。
        return (10 * max(0, near) + max(0, 13 - j) + min(max(0, rr), 8)
                + 10 * max(dif, 0) + (2 if j <= 13 else 0)
                + pit_bonus(close[extra], high[extra], low[extra], tops[extra]))

    return score
