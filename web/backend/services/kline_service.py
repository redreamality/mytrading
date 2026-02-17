"""K 线数据服务。

Feature #39: GET /api/kline/{code} K 线 API
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from web.backend.exceptions import NotFoundError
from web.backend.schemas.kline import IndicatorSeries, KlineBar, KlineResponse

logger = logging.getLogger(__name__)

# 策略到指标的映射
STRATEGY_INDICATORS: dict[str, list[str]] = {
    "bbi_kdj": ["BBI", "K", "D", "J", "DIF"],
    "peak_kdj": ["K", "D", "J", "DIF"],
    "bbi_short_long": ["BBI", "DIF"],
    "breakout_volume": ["K", "D", "J", "DIF"],
    "big_bullish": ["ZXDQ", "ZXDKX"],
    "super_b1": ["BBI", "K", "D", "J"],
}


def _get_project_root() -> Path:
    """获取项目根目录。"""
    return Path(__file__).resolve().parents[3]


def _load_kline_csv(code: str, adjust: str = "qfq") -> pd.DataFrame:
    """从 CSV 文件加载 K 线数据。

    Parameters
    ----------
    code : str
        股票代码，如 "000001"
    adjust : str
        复权方式，默认 "qfq"

    Returns
    -------
    pd.DataFrame
        包含 date, open, high, low, close, volume 列

    Raises
    ------
    NotFoundError
        CSV 文件不存在时抛出
    """
    project_root = _get_project_root()
    csv_path = project_root / "data" / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
    if not csv_path.exists():
        raise NotFoundError(
            message=f"股票 {code} 的 K 线数据不存在",
            detail=str(csv_path),
        )
    df = pd.read_csv(csv_path, parse_dates=["date"])
    df.sort_values("date", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def _compute_indicators(df: pd.DataFrame, indicator_names: list[str]) -> dict[str, pd.Series]:
    """计算技术指标。

    Parameters
    ----------
    df : pd.DataFrame
        K 线数据（需要足够的预热数据）
    indicator_names : list[str]
        需要计算的指标名称列表

    Returns
    -------
    dict[str, pd.Series]
        指标名到 Series 的映射
    """
    from mytrading.indicators import compute_bbi, compute_dif, compute_kdj, compute_zx_lines

    results: dict[str, pd.Series] = {}
    needed = set(indicator_names)

    if "BBI" in needed:
        results["BBI"] = compute_bbi(df)

    if needed & {"K", "D", "J"}:
        kdj_df = compute_kdj(df)
        if "K" in needed:
            results["K"] = kdj_df["K"]
        if "D" in needed:
            results["D"] = kdj_df["D"]
        if "J" in needed:
            results["J"] = kdj_df["J"]

    if "DIF" in needed:
        results["DIF"] = compute_dif(df)

    if needed & {"ZXDQ", "ZXDKX"}:
        zxdq, zxdkx = compute_zx_lines(df)
        if "ZXDQ" in needed:
            results["ZXDQ"] = zxdq
        if "ZXDKX" in needed:
            results["ZXDKX"] = zxdkx

    return results


def _detect_signal_date(
    df: pd.DataFrame,
    strategy_name: str,
) -> str | None:
    """检测数据末尾的信号日期。

    Parameters
    ----------
    df : pd.DataFrame
        K 线数据
    strategy_name : str
        策略名称

    Returns
    -------
    str | None
        信号日期字符串 (YYYY-MM-DD) 或 None
    """
    try:
        from mytrading.strategies import get_strategy

        config_path = _get_project_root() / "configs" / "strategies.json"
        params: dict = {}
        if config_path.exists():
            config = json.loads(config_path.read_text(encoding="utf-8"))
            params = config.get(strategy_name, {}).get("params", {})

        strategy = get_strategy(strategy_name, **params)

        # 使用最后一个交易日作为目标日期
        last_date = df["date"].iloc[-1]
        hist = df.copy()
        if hasattr(strategy, "_prepare_history"):
            hist = strategy._prepare_history(hist)

        if strategy._passes_filters(hist):
            return pd.Timestamp(last_date).strftime("%Y-%m-%d")
    except Exception:
        logger.debug("信号检测失败: strategy=%s", strategy_name, exc_info=True)

    return None


def get_kline_with_indicators(
    code: str,
    strategy: str | None = None,
    days: int = 60,
) -> KlineResponse:
    """获取 K 线数据及技术指标。

    Parameters
    ----------
    code : str
        股票代码
    strategy : str | None
        策略名称，用于确定计算哪些指标
    days : int
        返回的 K 线天数

    Returns
    -------
    KlineResponse
        K 线数据、指标序列和信号日期
    """
    # 加载 K 线数据，多取预热数据（指标计算需要历史窗口）
    warmup = 120  # BBI 需要较长窗口
    df = _load_kline_csv(code)

    if len(df) == 0:
        return KlineResponse(code=code, kline_data=[], indicators=[])

    # 截取最近 days + warmup 天用于指标计算
    total_needed = days + warmup
    df_calc = df.tail(total_needed).copy()
    df_calc.reset_index(drop=True, inplace=True)

    # 计算指标
    indicator_names = STRATEGY_INDICATORS.get(strategy, []) if strategy else []
    raw_indicators = _compute_indicators(df_calc, indicator_names) if indicator_names else {}

    # 检测信号日期
    signal_date: str | None = None
    if strategy:
        signal_date = _detect_signal_date(df_calc, strategy)

    # 截取最近 days 天返回
    df_result = df_calc.tail(days).copy()
    df_result.reset_index(drop=True, inplace=True)

    # 构造 K 线数据
    kline_data: list[KlineBar] = []
    for _, row in df_result.iterrows():
        kline_data.append(
            KlineBar(
                date=pd.Timestamp(row["date"]).strftime("%Y-%m-%d"),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=int(row["volume"]),
            )
        )

    # 构造指标序列（截取最近 days 天）
    indicators: list[IndicatorSeries] = []
    start_idx = len(df_calc) - days
    for name in indicator_names:
        if name in raw_indicators:
            series = raw_indicators[name]
            # 截取对应的 days 天
            values_slice = series.iloc[start_idx:].tolist()
            # 将 NaN 转为 None
            values = [None if pd.isna(v) else round(float(v), 4) for v in values_slice]
            indicators.append(IndicatorSeries(name=name, values=values))

    return KlineResponse(
        code=code,
        kline_data=kline_data,
        indicators=indicators,
        signal_date=signal_date,
    )
