from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

from rq2.sources.juchao_client import (
    JuchaoClient,
    JuchaoClientConfig,
    build_detail_url,
)


DEFAULT_KEYWORDS: tuple[str, ...] = (
    "产品价格上调",
    "销售价格上调",
    "产品涨价",
    "上调销售价格",
    "调价公告",
    "价格上调公告",
    "主要产品价格",
    "产品调价",
    "提价",
    "涨价",
    "上调",
    "调整产品价格",
    "精矿交易价格",
    "调整销售价格",
    "销售价格调整",
    "售价上调",
    "出厂价",
    "电价上调",
)

DEFAULT_TITLE_BLACKLIST: tuple[str, ...] = (
    "转股价格", "转股价",
    "回购价格", "回购股份",
    "换股价格",
    "权益分派", "利润分配",
    "员工持股", "限制性股票", "股票期权", "激励计划", "激励",
    "可转债", "可交换债",
    "票面利率", "票面",
    "公司债", "企业债", "债券", "可续期债",
    "存续期",
    "股东大会", "董事会", "监事会",
    "信用评级", "信用等级", "评级", "评级上调",
    "ESG", "社会责任",
)

MAIN_BOARD_PREFIXES: tuple[str, ...] = (
    "600", "601", "603", "605",   # 沪市主板
    "000", "001", "002", "003",   # 深市主板 / 中小板
    "300", "301",                  # 创业板
    "688",                         # 科创板
)


def search_price_announcements(
    keywords: Iterable[str] = DEFAULT_KEYWORDS,
    start_date: date | str = "2024-01-01",
    end_date: date | str = "today",
    client: JuchaoClient | None = None,
    title_blacklist: Iterable[str] | None = None,
) -> pd.DataFrame:
    cli = client or JuchaoClient(JuchaoClientConfig())
    sdate = _as_date_str(start_date)
    edate = _as_date_str(end_date)
    blacklist = tuple(title_blacklist) if title_blacklist is not None else DEFAULT_TITLE_BLACKLIST

    rows: list[dict] = []
    seen: set[str] = set()
    for kw in keywords:
        for item in cli.iter_announcements(kw, sdate, edate):
            row = _to_row(item, kw)
            if row is None:
                continue
            dedup_key = row["announcement_id"]
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            rows.append(row)

    df = pd.DataFrame(rows, columns=_OUTPUT_COLUMNS)
    if df.empty:
        return df
    df = df[df["stock_code"].str.startswith(MAIN_BOARD_PREFIXES)]
    df = df[~df["stock_name"].str.contains("ST|退", regex=True, na=False)]
    if blacklist:
        pattern = "|".join(re.escape(b) for b in blacklist)
        df = df[~df["title"].str.contains(pattern, regex=True, na=False)]
    df = df.sort_values("announcement_date", ascending=False).reset_index(drop=True)
    return df


def cache_announcements(df: pd.DataFrame, table_path: Path, ingest_date: date | None = None) -> Path:
    """Upsert 增量写入大表：concat 现有 + drop_duplicates by announcement_id + 倒序写回。"""
    table_path.parent.mkdir(parents=True, exist_ok=True)
    today = (ingest_date or date.today()).strftime("%Y-%m-%d")
    fresh = df.copy()
    if not fresh.empty:
        fresh["ingest_date"] = today
    if table_path.exists():
        existing = pd.read_csv(table_path, dtype={"stock_code": str, "announcement_id": str})
        merged = pd.concat([existing, fresh], ignore_index=True)
    else:
        merged = fresh
    if merged.empty:
        merged = pd.DataFrame(columns=list(_OUTPUT_COLUMNS) + ["ingest_date"])
    else:
        merged = merged.drop_duplicates(subset=["announcement_id"], keep="last")
        merged = merged.sort_values("announcement_date", ascending=False).reset_index(drop=True)
    merged.to_csv(table_path, index=False, encoding="utf-8-sig")
    return table_path


_OUTPUT_COLUMNS = (
    "announcement_date",
    "stock_code",
    "stock_name",
    "title",
    "url",
    "keyword_matched",
    "announcement_id",
)

_HL_TAG_RE = re.compile(r"</?em>")


def _to_row(item: dict, keyword: str) -> dict | None:
    code = item.get("secCode")
    name = item.get("secName")
    raw_title = item.get("announcementTitle") or ""
    ann_id = item.get("announcementId")
    org_id = item.get("orgId")
    ann_time_ms = item.get("announcementTime")
    if not (code and name and ann_id and org_id and ann_time_ms):
        return None
    title = _HL_TAG_RE.sub("", raw_title)
    tz = timezone(timedelta(hours=8))
    ann_dt = datetime.fromtimestamp(int(ann_time_ms) / 1000, tz=tz)
    return {
        "announcement_date": ann_dt.strftime("%Y-%m-%d"),
        "stock_code": str(code),
        "stock_name": str(name),
        "title": title,
        "url": build_detail_url(str(code), str(ann_id), str(org_id), int(ann_time_ms)),
        "keyword_matched": keyword,
        "announcement_id": str(ann_id),
    }


def _as_date_str(value: date | str) -> str:
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if value == "today":
        return date.today().strftime("%Y-%m-%d")
    datetime.strptime(value, "%Y-%m-%d")
    return value
