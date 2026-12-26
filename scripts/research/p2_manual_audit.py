from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re

import pandas as pd

OUT = Path("artifacts/research/p2_manual")
DOCS = Path("docs/research")
SYNC = Path("artifacts/automation/sync")
CUTOFF = "2026-12-15"
HEADING = re.compile(r"^#{1,4}\s+[^\n]*?(?<!\d)(\d{6})(?!\d)", re.M)
TAG = re.compile(r"^(?:[#*\-\s]+)?(?:交易结论|交易动作|是否买入|人工否决|交易评级|交易决策|"
                 r"交易建议|交易标签|选股评级|人工筛选|是否通过)[ ：:]", re.M)


def verification(folder, day, source):
    file = folder / "research_verification.json"
    check = json.loads(file.read_text(encoding="utf-8-sig")) if file.exists() else {}
    if not check.get("ok") or check.get("target_date") != day:
        return "", {}
    at = check.get("at", "")
    links = {}
    for item in check.get("reports") or []:
        if item.get("ok", True):
            links[PureWindowsPath(item["path"]).name] = item["sha256"]
    for key in ("combined_report", "report"):
        if check.get(key) and check.get(f"{key}_sha256"):
            links[PureWindowsPath(check[key]).name] = check[f"{key}_sha256"]
    referenced = check.get("report")
    if referenced and PureWindowsPath(referenced).name == "run_report.md":
        for code in check.get("researched_codes", []):
            source.setdefault(code, set()).add(folder / "run_report.md")
    return at, links


def matched_sources(stamp):
    source, content = {}, {}
    for path in sorted(DOCS.glob(f"selection-{stamp}-*.md")):
        text = path.read_text(encoding="utf-8-sig")
        content[path] = text
        suffix = path.stem.rsplit("-", 1)[-1]
        codes = [suffix] if re.fullmatch(r"\d{6}", suffix) else HEADING.findall(text)
        for code in codes:
            source.setdefault(code, set()).add(path)
    return source, content


def audit(file, calendar):
    stamp = file.stem[-8:]
    day = datetime.strptime(stamp, "%Y%m%d").date().isoformat()
    assert day in calendar
    next_day = next((d for d in calendar if d > day), None)
    pool = pd.read_csv(file, dtype=str, encoding="utf-8-sig")
    assert pool["股票代码"].is_unique
    source, content = matched_sources(stamp)
    at, hashes = verification(SYNC / stamp, day, source)
    timely = False
    if at and next_day:
        checked = datetime.fromisoformat(at.replace("Z", "+00:00"))
        close = datetime.fromisoformat(f"{day}T15:00:00+08:00")
        opening = datetime.fromisoformat(f"{next_day}T09:30:00+08:00")
        timely = checked.tzinfo is not None and close <= checked < opening
    rows = []
    for code, strategy in zip(pool["股票代码"], pool["选择器"]):
        paths = [p for p in sorted(source.get(code, [])) if p.is_file()]
        matched = []
        tags = []
        for path in paths:
            if path not in content:
                content[path] = path.read_text(encoding="utf-8-sig")
            if TAG.search(content[path]):
                tags.append(path.name)
            if hashes.get(path.name) == sha256(path.read_bytes()).hexdigest():
                matched.append(path.name)
        rows.append(dict(day=day, code=code, strategy=strategy, line="线生命周期" in strategy,
                         documented=bool(paths), sources="|".join(p.as_posix() for p in paths),
                         verified_at=at, sha256_match="|".join(matched), traceable=timely and bool(matched),
                         label_files="|".join(tags), next_day=next_day))
    return rows, dict(day=day, count=len(rows), documented=sum(x["documented"] for x in rows),
                      traceable=sum(x["traceable"] for x in rows), verified_at=at)


def main():
    calendar = sorted(set(pd.read_csv("data/index/sh000001.csv").date))
    calendar = [day for day in calendar if day <= CUTOFF]
    candidates, days = [], []
    for file in sorted(Path("artifacts/selection").glob("selection_result_????????.csv")):
        if "20260812" <= file.stem[-8:] <= CUTOFF.replace("-", ""):
            rows, summary = audit(file, calendar)
            candidates.extend(rows)
            days.append(summary)
    data, daily = pd.DataFrame(candidates), pd.DataFrame(days)
    assert not data.duplicated(["day", "code"]).any()
    assert daily["count"].sum() == len(data)
    assert (daily.traceable <= daily.documented).all()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, df in (("candidates", data), ("daily", daily)):
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
    print(daily.groupby(daily.day.str[:7]).agg({"day":"size", "count":"sum",
                                                "documented":"sum", "traceable":"sum"}))
    print(data.groupby("line").agg({"day":"size", "code":"nunique",
                                    "documented":"sum", "traceable":"sum"}))
    print("nonempty", (daily["count"] > 0).sum(), "traceable dates", (daily.traceable > 0).sum())
    print(daily[daily.documented != daily["count"]])
    print("tags", data[data.label_files != ""].label_files.unique()[:5])


if __name__ == "__main__":
    main()
