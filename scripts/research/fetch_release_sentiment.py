import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


SOURCE = "https://isaidumber.today/zh/releases"
DEST = Path(__file__).resolve().parents[2] / "research/model-releases/release-sentiment.json"
LABELS = ("T+24h", "T+72h", "T+7d 首周")


def point(cell):
    # The signed score delta is a child of the score element.
    raw = cell.select_one(".rc-cell-score").find(string=True, recursive=False).strip()
    score = None if raw in {"–", "—", "-"} else float(raw)
    if score is not None and not 0 <= score <= 100:
        raise ValueError(f"Invalid experience index: {raw}")
    count = re.search(r"n=([\d,]+)", cell.small.get_text())
    return [score, int(count[1].replace(",", ""))]


def model(row):
    link = row.select_one("a.rc-table-model")
    url = urljoin(SOURCE, link["href"])
    if not url.startswith("https://isaidumber.today/zh/model/"):
        raise ValueError(f"Unexpected model URL: {url}")
    cells = [row.select_one(f'td[data-label="{label}"]') for label in LABELS]
    progress = re.search(r"D\+\d+", row.select_one(".rc-col-verdict").get_text())
    if "进行中" in cells[-1].get_text() and not progress:
        raise ValueError(f"Missing first-week progress: {url}")
    return {
        "name": link.strong.find(string=True, recursive=False).strip(),
        "date": date.fromisoformat(link.small.get_text(strip=True)[:10]).isoformat(),
        "url": url,
        "points": [point(c) for c in cells],
        "progress": progress[0] if progress else "",
    }


def snapshot(html):
    page = BeautifulSoup(html, "html.parser")
    stamp = re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d) UTC", page.select_one(".footer-meta").get_text())
    updated = datetime.strptime(stamp[1], "%Y-%m-%d %H:%M").strftime("%Y-%m-%dT%H:%M:00Z")
    rows = [model(row) for row in page.select("table.rc-table tbody tr[data-release-item]")]
    expected = int(page.select_one('[data-release-filter="all"] .rc-tab-count').get_text())
    if not rows or len(rows) != expected or len({r["url"] for r in rows}) != expected:
        raise ValueError(f"Expected {expected} unique models, got {len(rows)} rows")
    return {"source": SOURCE, "updated": updated, "models": rows}


if __name__ == "__main__":
    response = requests.get(SOURCE, timeout=25)
    response.raise_for_status()
    data = snapshot(response.content)
    DEST.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(data["updated"], len(data["models"]), "models")
