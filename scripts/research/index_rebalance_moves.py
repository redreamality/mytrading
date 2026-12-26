import re
from pathlib import Path

import pandas as pd
import pymupdf

ROOT = Path("data/index_rebalance")
NAMES = ("沪深300", "中证500", "中证1000")


def from_pdf(path):
    index = None
    outs, ins = [], []
    with pymupdf.open(path) as doc:
        for page in doc:
            for x, _, _, _, word, *_ in page.get_text("words", sort=True):
                if x < 100 and word.startswith(("中证", "沪深")):
                    # 三张主表之后是 A 系列或备选名单，不能当成正式调整。
                    if index == NAMES[-1]:
                        return outs, ins
                    assert word in NAMES, (path, word)
                    index = word
                elif index and re.fullmatch(r"\d{6}", word):
                    side = outs if x < page.rect.width / 2 else ins
                    side.append((index, word))
    return outs, ins


def from_excel(path):
    tables = pd.read_excel(path, dtype=str, sheet_name=["调出", "调入"])
    result = []
    for df in tables.values():
        subset = df.loc[df.iloc[:, 1].isin(NAMES)].iloc[:, 1:3]
        result.append(list(subset.itertuples(index=False, name=None)))
    return result


def identify(g):
    date = g.effective.unique().item()
    key = g.url.unique().item().split("=")[-1]
    xlsx = ROOT / f"{key}_0.xlsx"
    outs, ins = from_excel(xlsx) if xlsx.exists() else from_pdf(xlsx.with_suffix(".pdf"))
    expected = list(zip(g.index_name, g.code))
    assert sorted(ins) == sorted(expected), date
    assert sorted(i for i, _ in outs) == sorted(i for i, _ in ins), date
    assert not set(ins).intersection(outs), date
    prior = {code: idx for idx, code in outs}
    assert len(prior) == len(outs) == g.code.nunique(), date
    assert all(re.fullmatch(r"\d{6}", c) for c in prior), date
    return g[["effective", "code", "index_name"]].assign(
        from_index=g.code.map(prior).fillna("外部")
    )


if __name__ == "__main__":
    data = pd.read_csv(ROOT / "csi.csv", dtype=str)
    grouped = data[data.index_name.isin(NAMES)].groupby("effective")
    moves = pd.concat(identify(g) for _, g in grouped)
    print(pd.crosstab(moves.from_index, moves.index_name, margins=True))
    moves.to_csv(ROOT / "csi_moves.csv", encoding="utf-8-sig", index=False)
