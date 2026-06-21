from __future__ import annotations

import numpy as np


def build_bbi_diff_prefix_sums(bbi: np.ndarray):
    bbi_diff = np.diff(bbi)
    nan_mask = np.isnan(bbi_diff)
    is_neg = (bbi_diff < 0).astype(np.float64)
    is_neg[nan_mask] = 0.0
    is_valid = (~nan_mask).astype(np.float64)
    cumsum_neg = np.empty(len(is_neg) + 1)
    cumsum_valid = np.empty(len(is_valid) + 1)
    cumsum_neg[0] = 0.0
    cumsum_valid[0] = 0.0
    np.cumsum(is_neg, out=cumsum_neg[1:])
    np.cumsum(is_valid, out=cumsum_valid[1:])
    bbi_notnan = ~np.isnan(bbi)
    first_valid = int(np.argmax(bbi_notnan)) if bbi_notnan.any() else -1
    return cumsum_neg, cumsum_valid, first_valid


def check_bbi_uptrend_prefix_sum(
    *,
    bbi: np.ndarray,
    cumsum_neg: np.ndarray,
    cumsum_valid: np.ndarray,
    first_valid_bbi: int,
    end: int,
    tail_len: int,
    min_w: int,
    max_w: int,
    q_thr: float,
) -> bool:
    window_start = max(0, end - tail_len)
    seg_first_valid = max(window_start, first_valid_bbi)
    n_valid = end - seg_first_valid
    if n_valid < min_w:
        return False

    longest = min(n_valid, max_w)
    for w in range(longest, min_w - 1, -1):
        seg_start = end - w
        if seg_start < seg_first_valid or bbi[seg_start] <= 0:
            continue
        diff_len = int(cumsum_valid[end - 1] - cumsum_valid[seg_start])
        if diff_len == 0:
            continue
        neg_count = int(cumsum_neg[end - 1] - cumsum_neg[seg_start])
        q_index = int(q_thr * (diff_len - 1))
        if neg_count <= q_index:
            return True
        if neg_count > q_index + 1:
            continue
        diffs = np.diff(bbi[seg_start:end])
        diffs = diffs[~np.isnan(diffs)]
        if np.quantile(diffs, q_thr) >= 0:
            return True
    return False


def check_bbi_uptrend_fast(
    bbi_seg: np.ndarray,
    *,
    bbi_min_window: int,
    max_window: int,
    bbi_q_threshold: float,
) -> bool:
    valid = bbi_seg[~np.isnan(bbi_seg)]
    if len(valid) < bbi_min_window:
        return False
    for w in range(min(len(valid), max_window), bbi_min_window - 1, -1):
        seg = valid[-w:]
        if seg[0] <= 0:
            continue
        if np.quantile(np.diff(seg), bbi_q_threshold) >= 0:
            return True
    return False
