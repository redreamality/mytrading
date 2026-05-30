from __future__ import annotations

import pandas as pd

from rq3.ths_amount_parse import parse_amount


# 资产负债表字段（THS stock_financial_debt_ths）。值为该字段的候选中文列名，按优先级取第一个存在者。
_BALANCE_FIELDS: dict[str, tuple[str, ...]] = {
    "contract_liabilities": ("合同负债",),
    "advance_receipts": ("预收款项",),
    "inventory": ("存货",),
    "construction_in_progress": ("在建工程合计", "其中：在建工程", "在建工程"),
    "accounts_receivable": ("应收账款", "应收票据及应收账款"),
}

# 现金流量表字段（THS stock_financial_cash_ths）。
_CASH_FIELDS: dict[str, tuple[str, ...]] = {
    "capex_cash_flow": ("购建固定资产、无形资产和其他长期资产支付的现金",),
    "sales_cash_received": ("销售商品、提供劳务收到的现金",),
}

# 利润表字段（THS stock_financial_benefit_ths）。
_BENEFIT_FIELDS: dict[str, tuple[str, ...]] = {
    "operating_cost": ("其中：营业成本",),
}


def _extract(raw: pd.DataFrame, field_map: dict[str, tuple[str, ...]]) -> pd.DataFrame:
    out = pd.DataFrame()
    out["report_period"] = pd.to_datetime(raw["报告期"], errors="coerce")
    for field, candidates in field_map.items():
        col = next((c for c in candidates if c in raw.columns), None)
        out[field] = raw[col].map(parse_amount) if col else float("nan")
    return out.dropna(subset=["report_period"])


def extract_balance(raw: pd.DataFrame) -> pd.DataFrame:
    df = _extract(raw, _BALANCE_FIELDS)
    # 2017 新收入准则前用预收款项、之后并入合同负债，两者择一非空者合并为统一口径。
    df["contract_liabilities_merged"] = df["contract_liabilities"].fillna(df["advance_receipts"])
    return df


def extract_cash(raw: pd.DataFrame) -> pd.DataFrame:
    return _extract(raw, _CASH_FIELDS)


def extract_benefit(raw: pd.DataFrame) -> pd.DataFrame:
    return _extract(raw, _BENEFIT_FIELDS)


ALL_FIELDS: tuple[str, ...] = (
    "contract_liabilities",
    "advance_receipts",
    "contract_liabilities_merged",
    "inventory",
    "construction_in_progress",
    "accounts_receivable",
    "capex_cash_flow",
    "sales_cash_received",
    "operating_cost",
)
