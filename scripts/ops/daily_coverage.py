from __future__ import annotations

import datetime as dt
import re
import shutil
from pathlib import Path

import pandas as pd

from daily_records import require
from mytrading.market_data.mktcap import build_universe_from_mktcap
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.scheduler_blacklist import load_blacklist
from mytrading.market_data.scheduler_config import SyncConfig
from mytrading.market_data.scheduler_failures import load_failed_codes


def sync_counts(record):
    text = record["stdout_tail"]
    entries = re.findall(r"^  \[(OK|FAILED)\] (\w+): (.*)$", text, re.M)
    tasks = {name: status for status, name, _ in entries}
    require(len(entries) == 4 and set(tasks) == {"mktcap", "index", "kline", "active_market_value"}
            and tasks["mktcap"] == tasks["index"] == "OK", "同步报告不完整或必需任务失败")
    messages = {name: detail for _, name, detail in entries}
    cap = re.match(r"date=(\d{8})\b", messages["mktcap"])
    counts = re.match(r"total=(\d+) ok=(\d+) updated=\d+ failed=(\d+)\b", messages["kline"])
    require(cap and counts, "无法核验市值日期或 K 线统计")
    total, ok, failed = map(int, counts.groups())
    require(total > 0 and ok + failed == total and (tasks["kline"] == "FAILED") == bool(failed)
            and record["returncode"] == int(bool(failed)), "同步退出码或 K 线统计异常")
    require(failed < 50, f"K 线失败数达到门槛：{failed}（需少于 50）")
    return cap[1], total, failed


def has_bar(path: Path, day: dt.date):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        stream.seek(max(0, path.stat().st_size - 1024))
        tail = stream.read().rstrip().splitlines()
    return bool(tail) and tail[-1].split(b",", 1)[0] == day.isoformat().encode()


def verified_pool(day, root, record):
    stamp, total, failed = sync_counts(record)
    config = SyncConfig()
    snapshot_day = dt.datetime.strptime(stamp, "%Y%m%d").date()
    require(0 <= (day - snapshot_day).days <= config.mktcap_max_age_days, "市值快照日期超出同步窗口")
    paths = MarketDataPaths(root)
    frame = pd.read_csv(paths.mktcap_snapshot_path(yyyymmdd=stamp), dtype={"code": str})
    pool = set(build_universe_from_mktcap(
        mktcap=frame, min_mktcap=config.min_mktcap, max_mktcap=config.max_mktcap,
        exclude_gem_star_bj=config.exclude_gem_star_bj,
    )) - load_blacklist(paths)
    require(len(pool) == total, f"股票池与 Sync Report 不符：{len(pool)}/{total}")
    meta = paths.failed_stocks_path
    excluded = set(meta.read_text("utf-8-sig").split()) if meta.exists() else set()
    require(excluded == set(load_failed_codes(paths)) and len(excluded) == failed and excluded <= pool,
            "失败清单与同步报告或股票池不一致")
    codes = pool - excluded
    missing = sorted(c for c in codes if not has_bar(paths.kline_day_path(code=c, adjust="qfq"), day))
    require(not missing, f"同步成功股票缺目标日 K 线：{missing[:10]}")
    return codes, dict(snapshot_date=snapshot_day.isoformat(), pool_size=total, excluded=sorted(excluded))


def freeze_inputs(day, data_root, *, include_active, codes=None, snapshot_date=None):
    destination = data_root / "selection_inputs" / day.strftime("%Y%m%d")
    destination.mkdir(parents=True, exist_ok=True)
    stamp = (snapshot_date or day.isoformat()).replace("-", "")
    paths = MarketDataPaths(data_root)
    files = list((data_root / "index").rglob("*"))
    if include_active:
        files.extend((data_root / "active_market_value").rglob("*"))
    files.append(paths.mktcap_snapshot_path(yyyymmdd=stamp))
    if codes is None:
        files.extend((data_root / "kline").glob("*.csv"))
        files.extend((paths.kline_day_dir / "qfq").glob("*.csv"))
    else:
        files.extend(paths.kline_day_path(code=c, adjust="qfq") for c in sorted(codes))
    for source in files:
        if not source.is_file():
            continue
        target = destination / source.relative_to(data_root)
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    if codes is not None:
        frozen = MarketDataPaths(destination)
        bars = list((frozen.kline_day_dir / "qfq").glob("*.csv"))
        require({p.stem for p in bars} == codes and all(has_bar(p, day) for p in bars),
                "冻结 K 线与当日可用股票池不符")
        require(list(frozen.mktcap_dir.glob("mktcap_*.csv")) == [frozen.mktcap_snapshot_path(yyyymmdd=stamp)],
                "冻结市值快照不符")
    return destination
