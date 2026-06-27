from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from mytrading import cli_main as mytrading_cli
from mytrading.market_data.active_market_codec import (
    encode_typed_map,
    encode_varint,
    typed_map_int,
    typed_map_string,
    wrapper_bytes_field,
)
from mytrading.market_data.active_market_protocol import (
    action_from_frame,
    build_kline_query_frame,
    decode_kline_frame,
)
from mytrading.market_data.active_market_value import fetch_active_market_value_daily
from mytrading.market_data.paths import MarketDataPaths
from mytrading.market_data.provenance import ProvenanceStore


def test_0amv_protocol_decodes_daily_kline_response() -> None:
    frame = _response_frame(
        [
            {
                1: 20260623,
                2: 2598493,
                3: 2560981,
                4: 2658903,
                5: 2543597,
                6: 151693197312,
                7: 3440492150784,
            }
        ]
    )

    metadata, rows = decode_kline_frame(frame)

    assert metadata["action"] == "ez08.zntr.hq.kline.p"
    assert rows[0]["date"] == 20260623
    assert rows[0]["open"] == 2598.493
    assert rows[0]["high"] == 2658.903
    assert rows[0]["low"] == 2543.597
    assert rows[0]["close"] == 2560.981


def test_0amv_query_frame_uses_private_kline_action() -> None:
    frame = build_kline_query_frame(num=-550)

    assert frame.startswith(b"\xfe")
    assert action_from_frame(frame) == "ez08.zntr.hq.kline.q"


def test_fetch_active_market_value_merges_latest_into_cache(monkeypatch, tmp_path: Path) -> None:
    paths = MarketDataPaths(tmp_path / "data")
    prov = ProvenanceStore(paths.provenance_path)
    paths.active_market_value_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [{"date": "2026-06-20", "open": 1, "high": 1, "low": 1, "close": 1, "volume": 10, "amount": 20}]
    ).to_csv(paths.active_market_value_daily_path, index=False, encoding="utf-8-sig")

    monkeypatch.setattr(
        "mytrading.market_data.active_market_value.fetch_latest_0amv_daily",
        lambda **_: (
            {"remote": "127.0.0.1", "action": "ez08.zntr.hq.kline.p"},
            [_latest_row()],
        ),
    )

    df, source = fetch_active_market_value_daily(paths=paths, prov=prov)

    assert source == "0amv-private-tcp"
    assert df["date"].astype(str).tolist() == ["2026-06-20", "2026-06-23"]
    assert paths.active_market_value_metadata_path.exists()
    provenance = json.loads(paths.provenance_path.read_text(encoding="utf-8"))
    assert provenance["active_market_value/0AMV/day"]["max_date"] == "2026-06-23"


def test_fetch_active_market_cli_writes_daily_file(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "mytrading.market_data.active_market_value.fetch_latest_0amv_daily",
        lambda **_: (
            {"remote": "127.0.0.1", "action": "ez08.zntr.hq.kline.p"},
            [_latest_row()],
        ),
    )

    code = mytrading_cli.main(["data", "fetch-active-market", "--data-root", str(tmp_path / "data")])

    paths = MarketDataPaths(tmp_path / "data")
    df = pd.read_csv(paths.active_market_value_daily_path, encoding="utf-8-sig")
    assert code == 0
    assert df["date"].tolist() == ["2026-06-23"]
    assert float(df.loc[0, "close"]) == 2560.981


def _response_frame(records: list[dict[int, int]], *, decm: int = 3) -> bytes:
    record_blob = _record_list(records)
    payload = encode_typed_map(
        [
            ("secucode", typed_map_string("Z_SK0AMV")),
            ("period", typed_map_string("day")),
            ("decm", typed_map_int(decm)),
            ("list", bytes([0x0D]) + encode_varint(len(record_blob)) + record_blob),
        ]
    )
    body = b"\xc9\x01" + wrapper_bytes_field(3, b"ez08.zntr.hq.kline.p") + wrapper_bytes_field(8, payload)
    return b"\xfe" + len(body).to_bytes(4, "big") + body


def _record_list(records: list[dict[int, int]]) -> bytes:
    out = bytearray(encode_varint(len(records)))
    for fields in records:
        record = bytearray(b"\xc9\x01")
        for field, value in fields.items():
            record += encode_varint((field << 3) | 0) + encode_varint(value)
        out += encode_varint(len(record)) + record
    return bytes(out)


def _latest_row() -> dict[str, float | int]:
    return {
        "date": 20260623,
        "open": 2598.493,
        "high": 2658.903,
        "low": 2543.597,
        "close": 2560.981,
        "volume": 151693197312,
        "amount": 3440492150784,
    }
