from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Iterator

import requests


CNINFO_QUERY_URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
DETAIL_URL_TEMPLATE = (
    "http://www.cninfo.com.cn/new/disclosure/detail"
    "?stockCode={code}&announcementId={ann_id}&orgId={org_id}"
    "&announcementTime={ann_time}"
)
PAGE_SIZE = 30
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) rq2-research/0.1"
)


@dataclass(frozen=True)
class JuchaoClientConfig:
    min_interval_sec: float = 1.0
    max_retries: int = 3
    backoff_base_sec: float = 2.0
    timeout_sec: float = 20.0
    column: str = "szse"


class JuchaoClient:
    """巨潮 hisAnnouncement/query JSON 接口的薄封装。

    SRP：只负责 HTTP 通信 + 翻页 + 限速 + 重试，不做业务过滤。
    """

    def __init__(self, config: JuchaoClientConfig | None = None) -> None:
        self._cfg = config or JuchaoClientConfig()
        self._last_request_ts: float = 0.0
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": USER_AGENT})

    def iter_announcements(
        self,
        keyword: str,
        start_date: str,
        end_date: str,
    ) -> Iterator[dict]:
        page = 1
        total_pages = 1
        while page <= total_pages:
            payload = self._build_payload(keyword, start_date, end_date, page)
            data = self._post_with_retry(payload)
            total = int(data.get("totalAnnouncement") or 0)
            if total == 0:
                return
            total_pages = math.ceil(total / PAGE_SIZE)
            for item in data.get("announcements") or []:
                yield item
            page += 1

    def _build_payload(
        self, keyword: str, start_date: str, end_date: str, page: int
    ) -> dict:
        return {
            "pageNum": str(page),
            "pageSize": str(PAGE_SIZE),
            "column": self._cfg.column,
            "tabName": "fulltext",
            "plate": "",
            "stock": "",
            "searchkey": keyword,
            "secid": "",
            "category": "",
            "trade": "",
            "seDate": f"{start_date}~{end_date}",
            "sortName": "",
            "sortType": "",
            "isHLtitle": "true",
        }

    def _post_with_retry(self, payload: dict) -> dict:
        last_exc: Exception | None = None
        for attempt in range(1, self._cfg.max_retries + 1):
            self._respect_rate_limit()
            try:
                r = self._session.post(
                    CNINFO_QUERY_URL,
                    data=payload,
                    timeout=self._cfg.timeout_sec,
                )
                self._last_request_ts = time.monotonic()
                if r.status_code == 429:
                    raise requests.HTTPError("429 Too Many Requests")
                r.raise_for_status()
                return r.json()
            except (requests.RequestException, ValueError) as exc:
                last_exc = exc
                if attempt == self._cfg.max_retries:
                    break
                time.sleep(self._cfg.backoff_base_sec * (2 ** (attempt - 1)))
        raise RuntimeError(
            f"cninfo query failed after {self._cfg.max_retries} retries: {last_exc}"
        )

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request_ts
        wait = self._cfg.min_interval_sec - elapsed
        if wait > 0:
            time.sleep(wait)


def build_detail_url(code: str, ann_id: str, org_id: str, ann_time_ms: int) -> str:
    from datetime import datetime, timezone, timedelta

    tz = timezone(timedelta(hours=8))
    ts = datetime.fromtimestamp(ann_time_ms / 1000, tz=tz).strftime("%Y-%m-%d")
    return DETAIL_URL_TEMPLATE.format(
        code=code, ann_id=ann_id, org_id=org_id, ann_time=ts
    )
