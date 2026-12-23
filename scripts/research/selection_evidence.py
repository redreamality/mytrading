from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

from daily_records import dated, digest, require, save, stamp_for
from mytrading.config import create_strategy_from_definition, load_strategies_config
from mytrading.market_data.paths import MarketDataPaths


def snapshot(paths, target):
    path = paths.mktcap_snapshot_path(yyyymmdd=stamp_for(target))
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    names = {r["code"].zfill(6): r["name"] for r in rows}
    require(names and len(names) == len(rows), "市值快照为空或重复")
    return names


def confirm(paths, target, strategy, code, name):
    import pandas as pd
    from mytrading.indicators import compute_rsv, compute_dif
    from mytrading.market_data.csv_io import read_csv

    frame = read_csv(paths.kline_day_path(code=code, adjust="qfq"))
    frame = frame[frame.date <= target].sort_values("date").reset_index(drop=True)
    require(not frame.empty and frame.iloc[-1].date == target and frame.iloc[-1].volume > 0
            and code in strategy.select(pd.Timestamp(target), {code: frame}), f"{code} 单票复核失败")
    if strategy.name == "bbi_short_long":
        params = load_strategies_config()[strategy.name]["params"]
        short, long = [compute_rsv(frame, params[k]).tail(params["m"]) for k in ("n_short", "n_long")]
        rationale = [f"短RSV {'→'.join(f'{s:.1f}' for s in short)}，长RSV最低{min(long):.1f}，"
                     f"DIF={compute_dif(frame).iloc[-1]:.3f}"]
    else:
        base = strategy
        while hasattr(base, "inner"):
            base = base.inner
        rationale = base.get_signal_rationale(base._prepare_history(frame))
    return dict(date=target, code=code, name=name, strategy=strategy.name, single_stock_confirmed=True,
                close=float(frame.iloc[-1].close), rationale=rationale)


def prepare(out, target, frozen, selection_root, degraded, *, coverage=None):
    paths = MarketDataPaths(frozen)
    stamp = stamp_for(target)
    config = load_strategies_config()
    coverage = coverage or {}
    names = snapshot(paths, coverage.get("snapshot_date", target))
    root = selection_root / stamp
    summary = json.loads((root / "summary.json").read_text("utf-8"))
    strategies = summary["strategies"]
    total = len(list((paths.kline_day_dir / "qfq").glob("*.csv")))
    if coverage:
        require(total + len(coverage["excluded"]) == coverage["pool_size"], "冻结股票池数量不符")
    require(total > 0 and summary["total_stocks"] == total and summary["date"] == target
            and set(strategies) == {n for n, c in config.items() if c.get("enabled", True)},
            "选股日期、扫描数或启用策略不符")
    results, picks, files = [], set(), [root / "summary.json"]
    for key, item in strategies.items():
        path = root / f"{key}.json"
        files.append(path)
        obj = json.loads(path.read_text("utf-8"))
        require(obj["date"] == target and obj["strategy"] == key and obj["total_stocks"] == total
                and obj["metadata"] == item["metadata"]
                and len(set(obj["picks"])) == len(obj["picks"]) == item["picks_count"], f"{key} 结果不符")
        strategy = create_strategy_from_definition(key, config[key], paths=paths)
        for code in obj["picks"]:
            picks.add(code)
            results.append(confirm(paths, target, strategy, code, names[code]))
    path = selection_root / f"selection_result_{stamp}.csv"
    if not picks and not path.exists():
        path.write_text("股票名称,股票代码,选择器,计划止损价,盈亏比,市值(亿元)\n", "utf-8-sig")
    files.append(path)
    with path.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == len(picks) and {r["股票代码"] for r in rows} == picks, "CSV 与策略不符")
    save(out / "selection_verification.json", dict(
        target_date=target, ok=True, strategies=strategies, candidates=sorted(picks),
        candidate_details=rows, all_enabled_strategies_completed=True,
        files=[dict(path=str(p.resolve()), sha256=digest(p.read_bytes())) for p in files]))
    save(out / "signal_evidence.json", dict(target_date=target, ok=True, results=results))
    save(out / "selection_inputs.json", dict(target_date=target, data_root=str(frozen.resolve()),
                                            degraded=degraded, scan_codes=total, **coverage))


def gate_note(target, strategies, degraded):
    if not degraded:
        return ""
    lines = ["0AMV 缺失，降级选股；不报告当日 0AMV 涨跌或市场状态。"]
    for key, item in strategies.items():
        gate = item["metadata"].get("red_layer_gate", {})
        if not gate.get("enabled"):
            lines.append(f"{key} 未启用 0AMV 门控。")
            continue
        decision = gate["last_decisions"][target]
        require(decision["regime"] == "missing" and decision["source_date"] is None and
                decision["allowed"] == (gate["missing_data"] == "allow") and
                (decision["allowed"] or not item["picks_count"]), "降级门控不符")
        action = "放行" if decision["allowed"] else "阻断"
        lines.append(f"{key} 按 missing_data={gate['missing_data']} {action}，门控拦截 {gate['filtered_count']} 条信号。")
    return "".join(lines)


def verified_inputs(out, target):
    selection = dated(out / "selection_verification.json", target)
    signals = dated(out / "signal_evidence.json", target)
    strategies, codes = selection["strategies"], selection["candidates"]
    require(selection["ok"] is True and signals["ok"] is True and strategies and
            selection["all_enabled_strategies_completed"] is True, "策略或信号核验未通过")
    require(codes == sorted(set(codes)) and all(re.fullmatch("[0-9]{6}", c) for c in codes),
            "候选代码错误")
    for item in selection.get("files", []):
        require(digest(Path(item["path"]).read_bytes()) == item["sha256"], "选股证据已变化")
    details = selection["candidate_details"]
    names = {r["股票代码"]: r["股票名称"] for r in details}
    require(len(details) == len(codes) and sorted(names) == codes, "候选明细错误")
    sources = ("selection_inputs", "frozen_data_verification", "final_data_verification")
    source = next((out / f"{key}.json" for key in sources if (out / f"{key}.json").exists()), None)
    require(source, "缺冻结输入证据")
    gate = dated(source, target)
    if source.stem != "selection_inputs":
        require(gate["selection_allowed"] and (gate["ok"] or gate.get("degraded_selection_allowed")
                and gate["isolated_without_0amv"] and gate["required_inputs_ok"]), "数据门禁未通过")
    degraded = gate.get("degraded", gate.get("degraded_selection_allowed", False))
    stamp = gate.get("snapshot_date", target) if source.stem == "selection_inputs" else target
    reference = snapshot(MarketDataPaths(Path(gate["data_root"])), stamp)
    require(all(names[c].strip() and names[c] == reference[c] and names[c] != c for c in codes),
            "候选名称与冻结市值快照不符")
    note = gate_note(target, strategies, degraded)
    if source.stem == "selection_inputs" and gate.get("excluded"):
        require(not set(codes).intersection(gate["excluded"]), "候选包含同步失败股票")
        note += f"K 线覆盖 {gate['scan_codes']}/{gate['pool_size']}，已排除 {'、'.join(gate['excluded'])}。"
    if stamp != target:
        note += f"市值快照日期：{stamp}。"
    rows = signals["results"]
    require(Counter(r["strategy"] for r in rows) == Counter({n: v["picks_count"] for n, v in strategies.items()})
            and len({(r["code"], r["strategy"]) for r in rows}) == len(rows)
            and {r["code"] for r in rows} == set(codes), "策略信号覆盖不符")
    technical = {code: [] for code in codes}
    for item in rows:
        code = item["code"]
        require(item["date"] == target and item["name"] == names[code]
                and item["single_stock_confirmed"] is True, f"{code} 信号证据不符")
        reason = "；".join(t.strip("。") for t in item.get("rationale", [])[:2])
        if not reason and "rsv_short" in item:
            reason = f"短RSV {item['rsv_short']}，长RSV最低{min(item['rsv_long']):.1f}，DIF={item['dif']:.3f}"
        require(reason, f"{code} 缺技术理由")
        technical[code].append(f"命中{item['strategy']}，{reason}")
    return ({c: names[c] for c in codes}, {c: "；".join(v) for c, v in technical.items()},
            strategies, note)
