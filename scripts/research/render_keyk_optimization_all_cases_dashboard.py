from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


HORIZONS = (30, 60, 120)
GROUPS = {
    "qboost_q2_boosted": "QBoost Q2 加权 addon",
    "addon_control": "Addon 对照",
    "tail": "Tail 右尾",
    "key_reclaim2": "Key reclaim2 base",
    "big_bullish_defensive": "Big bullish defensive",
}


def main() -> int:
    args = _parse_args()
    result = render_dashboard(Path(args.detail), Path(args.data_root), Path(args.output), args.adjust, int(args.page_size), args.requested_start, args.variant)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render paged all-case KeyK optimization dashboard.")
    p.add_argument("--detail", default="artifacts/research/keyk_tail_quality_boost_forward_gain_recheck/weighted_event_detail.csv")
    p.add_argument("--data-root", default="data")
    p.add_argument("--adjust", default="hfq", choices=["qfq", "hfq", "none"])
    p.add_argument("--output", default="artifacts/research/keyk_optimization_all_cases_2016")
    p.add_argument("--page-size", type=int, default=24)
    p.add_argument("--requested-start", default="2016-01-01")
    p.add_argument("--variant", default="cond_amount_ge5_combo")
    return p.parse_args()


def render_dashboard(detail_path: Path, data_root: Path, output_dir: Path, adjust: str, page_size: int, requested_start: str, variant: str) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "pages").mkdir(exist_ok=True)
    rows = _cases(detail_path, data_root, adjust, requested_start, variant)
    for idx, case in enumerate(rows, 1):
        case["id"] = idx
        case["page"] = (idx - 1) // page_size + 1
    _write_pages(output_dir / "pages", rows, page_size)
    manifest = _manifest(rows, page_size, requested_start, detail_path, adjust, variant)
    (output_dir / "dashboard.html").write_text(_html(manifest), encoding="utf-8")
    pd.DataFrame([{k: v for k, v in row.items() if k != "bars"} for row in rows]).to_csv(output_dir / "case_index.csv", index=False, encoding="utf-8-sig")
    _write_readme(output_dir / "README.md", manifest)
    return {"dashboard": str(output_dir / "dashboard.html"), "cases": len(rows), "pages": manifest["pages"]}


def _cases(detail_path: Path, data_root: Path, adjust: str, requested_start: str, variant: str) -> list[dict[str, Any]]:
    detail = pd.read_csv(detail_path, dtype={"code": str}, encoding="utf-8-sig")
    detail = detail[detail["variant"].eq(variant) & pd.to_datetime(detail["buy_signal_date"], errors="coerce").ge(pd.Timestamp(requested_start))].copy()
    cache: dict[str, pd.DataFrame] = {}
    out = []
    for raw in detail.sort_values(["buy_date", "code", "source"]).to_dict("records"):
        case = _case(raw, data_root, adjust, cache)
        if case:
            out.append(case)
    return out


def _case(raw: dict[str, Any], data_root: Path, adjust: str, cache: dict[str, pd.DataFrame]) -> dict[str, Any] | None:
    code = str(raw["code"]).zfill(6)
    df = _kline(data_root, adjust, code, cache)
    if df is None:
        return None
    buy_idx = _date_index(df, raw["buy_date"])
    signal_idx = _date_index(df, raw["buy_signal_date"])
    if buy_idx is None:
        return None
    start = max(0, (signal_idx if signal_idx is not None else buy_idx) - 45)
    end = min(len(df), buy_idx + 1 + 130)
    bars = _bars(df.iloc[start:end])
    metrics = _forward_metrics(df, buy_idx, float(raw["buy_price"]))
    source = str(raw["source"])
    raw_count = _num(raw.get("raw_count"))
    boosted = source == "addon" and raw_count >= 2
    default_weight = _num(raw.get("default_weight"))
    group = _group(source, boosted)
    return {
        "code": code, "source": source, "group": group, "group_title": GROUPS[group],
        "signal_date": str(raw["buy_signal_date"]), "buy_date": str(raw["buy_date"]),
        "buy_price": _num(raw["buy_price"]), "score": _num(raw.get("score")), "raw_count": raw_count,
        "volume_ratio20": _num(raw.get("volume_ratio20")), "amount_billion": _num(raw.get("amount_billion")),
        "turnover_rate": _num(raw.get("turnover_rate")), "sh000905_ret60": _num(raw.get("sh000905_ret60")),
        "default_weight": default_weight, "qboost_q2_weight": default_weight + (0.02 if boosted else 0.0),
        "is_qboost_q2": boosted, "bars": bars, **metrics,
    }


def _group(source: str, boosted: bool) -> str:
    if boosted:
        return "qboost_q2_boosted"
    if source == "addon":
        return "addon_control"
    return source if source in GROUPS else "tail"


def _kline(data_root: Path, adjust: str, code: str, cache: dict[str, pd.DataFrame]) -> pd.DataFrame | None:
    if code not in cache:
        path = data_root / "kline" / "cn-equity" / "day" / adjust / f"{code}.csv"
        if not path.exists():
            return None
        df = pd.read_csv(path, dtype={"date": str}, encoding="utf-8-sig")
        df["date"] = pd.to_datetime(df["date"])
        for col in ("open", "high", "low", "close", "volume"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
        cache[code] = df.sort_values("date").reset_index(drop=True)
    return cache[code]


def _date_index(df: pd.DataFrame, day: str) -> int | None:
    matches = df.index[df["date"].eq(pd.Timestamp(day))]
    return int(matches[0]) if len(matches) else None


def _forward_metrics(df: pd.DataFrame, buy_idx: int, buy_price: float) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for horizon in HORIZONS:
        future = df.iloc[buy_idx + 1: buy_idx + 1 + horizon]
        out[f"valid_{horizon}d"] = len(future) >= horizon
        out[f"available_{horizon}d"] = int(len(future))
        if future.empty:
            out[f"max_gain_{horizon}d"], out[f"days_to_max_{horizon}d"] = None, None
            continue
        idx = int(np.nanargmax(future["high"].to_numpy(dtype=float)))
        row = future.iloc[idx]
        out[f"max_gain_{horizon}d"] = float(row["high"]) / buy_price - 1.0
        out[f"days_to_max_{horizon}d"] = idx + 1
        if horizon == 120:
            out["max_date_120d"] = str(pd.Timestamp(row["date"]).date())
            out["max_price_120d"] = float(row["high"])
    return out


def _bars(df: pd.DataFrame) -> list[dict[str, Any]]:
    cols = ("open", "high", "low", "close", "volume")
    return [{"date": str(pd.Timestamp(row.date).date()), **{c: _num(getattr(row, c)) for c in cols}} for row in df.itertuples()]


def _write_pages(out_dir: Path, rows: list[dict[str, Any]], page_size: int) -> None:
    for page in range(1, (len(rows) + page_size - 1) // page_size + 1):
        chunk = rows[(page - 1) * page_size: page * page_size]
        text = "window.__KEYK_CASE_PAGES__=window.__KEYK_CASE_PAGES__||{};window.__KEYK_CASE_PAGES__[%d]=%s;\n" % (page, json.dumps({"page": page, "cases": chunk}, ensure_ascii=False, separators=(",", ":")))
        (out_dir / f"page_{page:03d}.js").write_text(text, encoding="utf-8")


def _manifest(rows: list[dict[str, Any]], page_size: int, requested_start: str, detail_path: Path, adjust: str, variant: str) -> dict[str, Any]:
    items = [{k: r[k] for k in ("id", "page", "code", "source", "group", "group_title", "signal_date", "buy_date", "max_gain_120d", "valid_120d", "raw_count", "score")} for r in rows]
    counts = {name: sum(1 for r in rows if r["group"] == name) for name in GROUPS}
    return {
        "title": "KeyK Optimization All Cases Dashboard", "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source_detail": str(detail_path), "requested_start": requested_start,
        "actual_start": min((r["signal_date"] for r in rows), default=""),
        "actual_end": max((r["signal_date"] for r in rows), default=""), "adjust": adjust,
        "variant": variant, "page_size": page_size, "pages": (len(rows) + page_size - 1) // page_size,
        "total_cases": len(rows), "counts": counts, "items": items,
    }


def _html(manifest: dict[str, Any]) -> str:
    template = Path(__file__).with_name("keyk_all_cases_dashboard_template.html")
    return template.read_text(encoding="utf-8").replace("__MANIFEST__", json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))


def _write_readme(path: Path, manifest: dict[str, Any]) -> None:
    lines = ["# KeyK Optimization All Cases Dashboard", "", f"- requested period: {manifest['requested_start']} 至今", f"- actual case period: {manifest['actual_start']} ~ {manifest['actual_end']}", f"- cases/pages: {manifest['total_cases']} / {manifest['pages']}", f"- source: `{manifest['source_detail']}`", "", "打开 `dashboard.html`；每页数据在 `pages/page_XXX.js` 中按需加载。"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _num(value: Any) -> float:
    return None if value is None or pd.isna(value) else round(float(value), 6)


if __name__ == "__main__":
    raise SystemExit(main())
