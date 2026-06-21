from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class BigBullishParams:
    quality_profile: str
    up_pct_threshold: float
    upper_wick_pct_max: float
    vol_lookback_n: int
    vol_multiple: float
    vol_multiple_max: float | None
    min_history: int
    require_bullish_close: bool
    ignore_zero_volume: bool
    close_lt_zxdq_mult: float
    line_source: str
    max_kdj_j: float | None
    prev_j_max: float | None
    prev_j_lookback: int
    require_j_turn_up: bool
    require_zhixing_right_side: bool
    price_position_lookback: int
    max_price_position: float | None
    entry_confirm_days: int
    entry_low_buffer: float
    entry_volume_max_ratio: float | None
    entry_require_reclaim_close: bool


def resolve_big_bullish_params(
    *,
    quality_profile: str,
    up_pct_threshold: float | None,
    upper_wick_pct_max: float | None,
    vol_lookback_n: int,
    vol_multiple: float | None,
    vol_multiple_max: float | None,
    min_history: int | None,
    require_bullish_close: bool,
    ignore_zero_volume: bool,
    close_lt_zxdq_mult: float | None,
    line_source: str | None,
    max_kdj_j: float | None,
    prev_j_max: float | None,
    prev_j_lookback: int,
    require_j_turn_up: bool | None,
    require_zhixing_right_side: bool | None,
    price_position_lookback: int,
    max_price_position: float | None,
    entry_confirm_days: int,
    entry_low_buffer: float,
    entry_volume_max_ratio: float | None,
    entry_require_reclaim_close: bool,
) -> BigBullishParams:
    defaults = _profile_defaults(quality_profile)
    params = BigBullishParams(
        quality_profile=quality_profile,
        up_pct_threshold=float(_pick(up_pct_threshold, defaults["up_pct_threshold"])),
        upper_wick_pct_max=float(_pick(upper_wick_pct_max, defaults["upper_wick_pct_max"])),
        vol_lookback_n=int(vol_lookback_n),
        vol_multiple=float(_pick(vol_multiple, defaults["vol_multiple"])),
        vol_multiple_max=_optional_float(_pick(vol_multiple_max, defaults["vol_multiple_max"])),
        min_history=0,
        require_bullish_close=bool(require_bullish_close),
        ignore_zero_volume=bool(ignore_zero_volume),
        close_lt_zxdq_mult=float(_pick(close_lt_zxdq_mult, defaults["close_lt_zxdq_mult"])),
        line_source=str(_pick(line_source, defaults["line_source"])),
        max_kdj_j=_optional_float(_pick(max_kdj_j, defaults["max_kdj_j"])),
        prev_j_max=_optional_float(_pick(prev_j_max, defaults["prev_j_max"])),
        prev_j_lookback=int(prev_j_lookback),
        require_j_turn_up=bool(_pick(require_j_turn_up, defaults["require_j_turn_up"])),
        require_zhixing_right_side=bool(_pick(require_zhixing_right_side, defaults["require_zhixing_right_side"])),
        price_position_lookback=int(price_position_lookback),
        max_price_position=_optional_float(_pick(max_price_position, defaults["max_price_position"])),
        entry_confirm_days=int(entry_confirm_days),
        entry_low_buffer=float(entry_low_buffer),
        entry_volume_max_ratio=_optional_float(entry_volume_max_ratio),
        entry_require_reclaim_close=bool(entry_require_reclaim_close),
    )
    history = int(min_history) if min_history is not None else default_min_history(params)
    return BigBullishParams(**{**asdict(params), "min_history": history})


def factor_kwargs(params: BigBullishParams) -> dict[str, object]:
    return {
        "close_lt_zxdq_mult": params.close_lt_zxdq_mult,
        "line_source": params.line_source,
        "vol_multiple_max": params.vol_multiple_max,
        "max_kdj_j": params.max_kdj_j,
        "prev_j_max": params.prev_j_max,
        "prev_j_lookback": params.prev_j_lookback,
        "require_j_turn_up": params.require_j_turn_up,
        "require_zhixing_right_side": params.require_zhixing_right_side,
        "price_position_lookback": params.price_position_lookback,
        "max_price_position": params.max_price_position,
    }


def precompute_kwargs(params: BigBullishParams) -> dict[str, object]:
    return {
        "up_pct_threshold": params.up_pct_threshold,
        "upper_wick_pct_max": params.upper_wick_pct_max,
        "vol_lookback_n": params.vol_lookback_n,
        "vol_multiple": params.vol_multiple,
        "min_history": params.min_history,
        "require_bullish_close": params.require_bullish_close,
        "ignore_zero_volume": params.ignore_zero_volume,
        "close_lt_zxdq_mult": params.close_lt_zxdq_mult,
        "line_source": params.line_source,
        "vol_multiple_max": params.vol_multiple_max,
        "max_kdj_j": params.max_kdj_j,
        "prev_j_max": params.prev_j_max,
        "prev_j_lookback": params.prev_j_lookback,
        "require_j_turn_up": params.require_j_turn_up,
        "require_zhixing_right_side": params.require_zhixing_right_side,
        "price_position_lookback": params.price_position_lookback,
        "max_price_position": params.max_price_position,
        "entry_confirm_days": params.entry_confirm_days,
        "entry_low_buffer": params.entry_low_buffer,
        "entry_volume_max_ratio": params.entry_volume_max_ratio,
        "entry_require_reclaim_close": params.entry_require_reclaim_close,
    }


def default_min_history(params: BigBullishParams) -> int:
    base = params.vol_lookback_n + 2
    if params.max_price_position is not None:
        base = max(base, params.price_position_lookback)
    if params.require_zhixing_right_side:
        base = max(base, 120)
    if params.line_source == "bbi":
        base = max(base, 24)
    return max(base, params.prev_j_lookback + 2)


def _profile_defaults(profile: str) -> dict[str, object]:
    if profile == "legacy":
        return _legacy_defaults()
    if profile == "wiki_strict":
        return _strict_defaults()
    if profile not in {"audit", "wiki"}:
        raise ValueError("quality_profile 应为 audit、wiki、wiki_strict 或 legacy")
    return {
        "up_pct_threshold": 0.05, "upper_wick_pct_max": 0.03,
        "vol_multiple": 5.0, "vol_multiple_max": None,
        "close_lt_zxdq_mult": 1.10, "line_source": "bbi",
        "max_kdj_j": 55.0, "prev_j_max": 13.0,
        "require_j_turn_up": False, "require_zhixing_right_side": False,
        "max_price_position": 0.80,
    }


def _strict_defaults() -> dict[str, object]:
    return {
        "up_pct_threshold": 0.05, "upper_wick_pct_max": 0.03,
        "vol_multiple": 5.0, "vol_multiple_max": 10.0,
        "close_lt_zxdq_mult": 1.10, "line_source": "bbi",
        "max_kdj_j": 55.0, "prev_j_max": 13.0,
        "require_j_turn_up": True, "require_zhixing_right_side": True,
        "max_price_position": 0.70,
    }


def _legacy_defaults() -> dict[str, object]:
    return {
        "up_pct_threshold": 0.04, "upper_wick_pct_max": 0.5,
        "vol_multiple": 1.5, "vol_multiple_max": None,
        "close_lt_zxdq_mult": 1.0, "line_source": "zxdq",
        "max_kdj_j": None, "prev_j_max": None,
        "require_j_turn_up": False, "require_zhixing_right_side": False,
        "max_price_position": None,
    }


def _pick(value, default):
    return default if value is None else value


def _optional_float(value) -> float | None:
    return None if value is None else float(value)
