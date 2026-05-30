"""9 条财报驱动双击信号纯函数。

约定: 输入 panel 是 financial_panel.visible_quarters 返回的"截至披露日可见"切片,
按 report_period 升序, 最后一行为触发报告期 Q, 倒数第二行 Q-1, 倒数第五行 Q-4。
每个信号返回 (lit, metrics); 必需字段缺失/NaN 时优雅降级返回 False(领先指标尤甚)。
"""
from __future__ import annotations

import math

import pandas as pd

SIGNAL_IDS = (
    "pnl_quantity_price_dual",
    "single_q_gm_inflection",
    "single_q_dnrnp_acceleration",
    "operating_leverage_proxy",
    "contract_liabilities_surge",
    "inventory_cycle_inflection",
    "capex_capacity_expansion",
    "ocf_quality_gate",
)
LEADING_SIGNAL_IDS = (
    "contract_liabilities_surge",
    "inventory_cycle_inflection",
    "capex_capacity_expansion",
)


def _finite(value: object) -> bool:
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _at(panel: pd.DataFrame, col: str, lag: int) -> float:
    """取触发报告期(末行)往前 lag 个季的值, 按 report_period 季偏移定位(容忍缺季)。"""
    if col not in panel.columns or "report_period" not in panel.columns or panel.empty:
        return float("nan")
    target = panel["report_period"].iloc[-1] - pd.offsets.QuarterEnd(lag)
    match = panel.loc[panel["report_period"] == target, col]
    if match.empty:
        return float("nan")
    return float(match.iloc[0])


def _yoy(panel: pd.DataFrame, col: str) -> float:
    cur, prev = _at(panel, col, 0), _at(panel, col, 4)
    if not (_finite(cur) and _finite(prev)) or prev == 0:
        return float("nan")
    return cur / prev - 1.0


def pnl_quantity_price_dual(panel: pd.DataFrame) -> tuple[bool, dict]:
    rev_yoy = _at(panel, "revenue_yoy", 0)
    gm_expand = _at(panel, "gross_margin", 0) - _at(panel, "gross_margin", 4)
    dnrnp_yoy = _at(panel, "deduct_nrnp_yoy", 0)
    m = {"revenue_yoy": rev_yoy, "gm_yoy_expand": gm_expand, "deduct_nrnp_yoy": dnrnp_yoy}
    if not all(_finite(v) for v in (rev_yoy, gm_expand, dnrnp_yoy)):
        return False, m
    lit = rev_yoy > 0 and gm_expand > 0 and dnrnp_yoy > rev_yoy
    return lit, m


def single_q_gm_inflection(panel: pd.DataFrame) -> tuple[bool, dict]:
    qoq = _at(panel, "gross_margin", 0) - _at(panel, "gross_margin", 1)
    yoy = _at(panel, "gross_margin", 0) - _at(panel, "gross_margin", 4)
    m = {"gm_qoq": qoq, "gm_yoy": yoy}
    if not (_finite(qoq) and _finite(yoy)):
        return False, m
    return qoq > 0 and yoy > 0, m


def single_q_dnrnp_acceleration(panel: pd.DataFrame) -> tuple[bool, dict]:
    cur = _at(panel, "deduct_nrnp_yoy", 0)
    prev = _at(panel, "deduct_nrnp_yoy", 1)
    accel = cur - prev if (_finite(cur) and _finite(prev)) else float("nan")
    m = {"dnrnp_yoy": cur, "dnrnp_accel": accel}
    if not _finite(cur):
        return False, m
    lit = cur > 0 and (_finite(accel) and accel > 0.5)
    return lit, m


def operating_leverage_proxy(panel: pd.DataFrame) -> tuple[bool, dict]:
    dnrnp = _at(panel, "deduct_nrnp_yoy", 0)
    rev = _at(panel, "revenue_yoy", 0)
    proxy = dnrnp - rev if (_finite(dnrnp) and _finite(rev)) else float("nan")
    m = {"op_leverage_proxy": proxy}
    if not _finite(proxy):
        return False, m
    return proxy > 0.02, m


def contract_liabilities_surge(panel: pd.DataFrame) -> tuple[bool, dict]:
    yoy = _yoy(panel, "contract_liabilities_merged")
    qoq = _at(panel, "contract_liabilities_merged", 0) - _at(panel, "contract_liabilities_merged", 1)
    m = {"contract_liab_yoy": yoy, "contract_liab_qoq": qoq}
    if not (_finite(yoy) and _finite(qoq)):
        return False, m
    return yoy > 0.5 and qoq > 0, m


def inventory_cycle_inflection(panel: pd.DataFrame) -> tuple[bool, dict]:
    dio_cur = _dio(panel, 0)
    dio_prev = _dio(panel, 1)
    rev_cur = _at(panel, "revenue_yoy", 0)
    rev_prev = _at(panel, "revenue_yoy", 1)
    dnrnp = _at(panel, "deduct_nrnp_yoy", 0)
    m = {"dio": dio_cur, "dio_prev": dio_prev}
    if not all(_finite(v) for v in (dio_cur, dio_prev, rev_cur, rev_prev, dnrnp)):
        return False, m
    lit = dio_cur < dio_prev and rev_cur > rev_prev and dnrnp > 0
    return lit, m


def _dio(panel: pd.DataFrame, lag: int) -> float:
    inv = _at(panel, "inventory", lag)
    cost = _at(panel, "operating_cost_q", lag)
    if not (_finite(inv) and _finite(cost)) or cost <= 0:
        return float("nan")
    return inv / cost * 365.0


def capex_capacity_expansion(panel: pd.DataFrame) -> tuple[bool, dict]:
    cip_yoy = _yoy(panel, "construction_in_progress")
    capex_yoy = _yoy(panel, "capex_cash_flow_q")
    m = {"cip_yoy": cip_yoy, "capex_yoy": capex_yoy}
    if not (_finite(cip_yoy) or _finite(capex_yoy)):
        return False, m
    lit = (_finite(cip_yoy) and cip_yoy > 0.3) or (_finite(capex_yoy) and capex_yoy > 0.3)
    return lit, m


def ocf_quality_gate(panel: pd.DataFrame) -> tuple[bool, dict]:
    ratio = _at(panel, "ocf_to_net_profit_ratio", 0)
    m = {"ocf_to_np": ratio}
    if not _finite(ratio):
        return False, m
    return ratio > 0.8, m


SIGNAL_FUNCS = {
    "pnl_quantity_price_dual": pnl_quantity_price_dual,
    "single_q_gm_inflection": single_q_gm_inflection,
    "single_q_dnrnp_acceleration": single_q_dnrnp_acceleration,
    "operating_leverage_proxy": operating_leverage_proxy,
    "contract_liabilities_surge": contract_liabilities_surge,
    "inventory_cycle_inflection": inventory_cycle_inflection,
    "capex_capacity_expansion": capex_capacity_expansion,
    "ocf_quality_gate": ocf_quality_gate,
}


def evaluate_all(panel: pd.DataFrame) -> dict:
    out: dict = {}
    for sid, func in SIGNAL_FUNCS.items():
        lit, metrics = func(panel)
        out[f"sig_{sid}"] = bool(lit)
        out.update(metrics)
    return out
