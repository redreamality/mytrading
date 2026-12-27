from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re

import pymupdf
import pandas as pd
import requests

ROOT = Path("data/index_rebalance")
API = "https://www.csindex.com.cn/csindex-home/announcement/queryAnnouncementById?id="
IDS = [13888, 14223, 14497, 14796, 15044, 15267, 15471, 15690, 3006000, 3006137, 3006324]


def fetch(key):
    meta = ROOT / f"{key}.json"
    if not meta.exists():
        r = requests.get(API + str(key), timeout=25)
        r.raise_for_status()
        meta.write_bytes(r.content)
    import json
    d = json.loads(meta.read_bytes())["data"]
    print(key, re.sub("<[^>]+>", "", d["content"])[:135], flush=True)
    for i, file in enumerate(d["enclosureList"]):
        dest = ROOT / f"{key}_{i}{Path(file['fileName']).suffix}"
        if not dest.exists():
            r = requests.get(file["fileUrl"], timeout=30)
            r.raise_for_status()
            dest.write_bytes(r.content)
        print(dest, file["fileName"], dest.stat().st_size)


def extract(key):
    import json
    d = json.loads((ROOT / f"{key}.json").read_bytes())["data"]
    d["content"] = re.sub("<[^>]+>", "", d["content"])
    day = re.search(r"(\d+)年(\d+)月(\d+)日收市后", d["content"])
    effective = pd.Timestamp(*map(int, day.groups())) + pd.offsets.BDay()
    if key < 14796:
        df = pd.read_excel(ROOT / f"{key}_0.xlsx", sheet_name="调入", dtype=str)
        picks = df[df.iloc[:, 0].isin(["000300", "000905", "000852"])].iloc[:, 1:4].values.tolist()
    else:
        with pymupdf.open(ROOT / f"{key}_0.pdf") as doc:
            body = "".join(p.get_text() for p in doc)
        sections = re.split(r"(沪深300|中证A?\d+)指数样本调整名单", re.sub(r"\s", "", body).split("沪深300指数备选")[0])
        picks = []
        for idx, part in zip(sections[1::2], sections[2::2]):
            pairs = re.findall(r"(\d{6})(.*?)(?=\d{6}|$)", part)
            assert len(pairs) % 2 == 0, (key, idx)
            picks.extend([idx, code, name] for code, name in pairs[1::2])
    result = pd.DataFrame(picks, columns=["index_name", "code", "name"])
    counts = result.index_name.value_counts()
    print(key, counts.to_dict())
    assert counts["中证1000"] == 100
    for idx, count in re.findall(r"(沪深300|中证A?\d+)指数更换(\d+)只", d["content"]):
        assert counts[idx] == int(count), (key, idx)
    return result.assign(announcement=d["publishDate"], effective=str(effective.date()), url=API + str(key))


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, IDS))
    pd.concat(map(extract, IDS)).to_csv(ROOT / "csi.csv", index=False, encoding="utf-8-sig")
