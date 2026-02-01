"""
峰值检测模块
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.signal import find_peaks


def find_peaks_in_df(
    df: pd.DataFrame,
    *,
    column: str = "high",
    distance: int | None = None,
    prominence: float | None = None,
    height: float | None = None,
    width: float | None = None,
    rel_height: float = 0.5,
    **kwargs: Any,
) -> pd.DataFrame:
    """
    在 DataFrame 中检测峰值

    Parameters
    ----------
    df : pd.DataFrame
        输入数据
    column : str, default "high"
        用于检测峰值的列名
    distance : int, optional
        相邻峰值之间的最小距离
    prominence : float, optional
        峰值的最小突出度
    height : float, optional
        峰值的最小高度
    width : float, optional
        峰值的最小宽度
    rel_height : float, default 0.5
        计算宽度时的相对高度
    **kwargs
        传递给 scipy.signal.find_peaks 的其他参数

    Returns
    -------
    pd.DataFrame
        包含峰值的 DataFrame，附加 'is_peak' 和 'peak_*' 属性列
    """
    if column not in df.columns:
        raise KeyError(f"'{column}' not found in DataFrame columns: {list(df.columns)}")

    y = df[column].to_numpy()

    indices, props = find_peaks(
        y,
        distance=distance,
        prominence=prominence,
        height=height,
        width=width,
        rel_height=rel_height,
        **kwargs,
    )

    peaks_df = df.iloc[indices].copy()
    peaks_df["is_peak"] = True

    # Flatten SciPy arrays into columns (only those with same length as indices)
    for key, arr in props.items():
        if isinstance(arr, (list, np.ndarray)) and len(arr) == len(indices):
            peaks_df[f"peak_{key}"] = arr

    return peaks_df
