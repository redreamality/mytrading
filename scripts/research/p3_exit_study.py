import argparse
from pathlib import Path
from time import perf_counter

import pandas as pd

from p3_exit_paths import DAYS, run_path


ROOT = Path("artifacts/research")
RETURNS = ["ret5", "ret10", "ret20", "dynamic", "no_stop", "no_profit_trim", "no_runner", "stop_only"]


def sample_pairs(limit):
    events = pd.read_csv(ROOT / "p2_validation/events.csv", dtype={"code": str})
    events["year"] = events.signal_date.str[:4]
    available = {str(d) for i, d in enumerate(DAYS[:-21]) if d.year == DAYS[i+21].year}
    valid = events[events.signal_date.isin(available)].drop_duplicates(["pair_id", "group"])
    select = valid[valid.group == "signal"].groupby(["year", "fold"]).sample(limit, random_state=1216)
    sample = valid.loc[valid.pair_id.isin(select.pair_id)].copy()
    assert len(sample) == limit * 50
    for field in ("entry_date", "signal_date"):
        sample[field] = pd.to_datetime(sample[field]).dt.date
    return sample.sort_values(["code", "entry_date"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=24)
    n = parser.parse_args().limit
    out = ROOT / "p3_exit"
    if n != 24:
        out /= f"pilot{n}"
    out.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    rows = []
    for event in sample_pairs(n).itertuples(index=False):
        result = dict(path_status=event.entry_status)
        if event.entry_status == "filled":
            result = run_path(event)
            if result.get("actual_reason") == "profit_runner_exit":
                result["no_runner"] = run_path(event, disable_runner=True)["dynamic"]
            else:
                result["no_runner"] = result.get("dynamic")
        rows.append({**event._asdict(), **result})
        if len(rows) % 100 == 0:
            print(len(rows), round(perf_counter() - start, 1), flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(out / "paths.csv", index=False, encoding="utf-8-sig")
    print(df.path_status.value_counts(), perf_counter() - start)


if __name__ == "__main__":
    main()
