from __future__ import annotations

from typing import Any

from mytrading.market_data.active_market_codec import (
    decode_value,
    encode_typed_map,
    parse_typed_map,
    parse_wrapper,
    read_varint,
    typed_map_int,
    typed_map_string,
    wrapper_bytes_field,
    wrapper_varint_field,
)


PRICE_FIELDS = {2: "open", 3: "close", 4: "high", 5: "low"}
ROW_FIELDS = [
    "date",
    "open",
    "close",
    "high",
    "low",
    "volume",
    "amount",
    "field8",
    "field9",
    "field10",
    "field11",
]


def build_kline_query_frame(
    *,
    seq: int = 417,
    secucode: str = "Z_SK0AMV",
    period: str = "day",
    date: int = 20991231,
    time_value: int = 235959,
    ext: int = 2,
    num: int = -1,
) -> bytes:
    payload = encode_typed_map(
        [
            ("secucode", typed_map_string(secucode)),
            ("period", typed_map_string(period)),
            ("date", typed_map_int(date)),
            ("time", typed_map_int(time_value)),
            ("ext", typed_map_int(ext)),
            ("num", typed_map_int(num)),
        ]
    )
    body = bytearray(b"\xc9\x01")
    body += wrapper_varint_field(1, seq)
    body += wrapper_bytes_field(3, b"ez08.zntr.hq.kline.q")
    body += wrapper_bytes_field(6, b"L=-1&S=6")
    body += wrapper_varint_field(7, 0)
    body += wrapper_bytes_field(8, payload)
    body += wrapper_varint_field(9, 0)
    body += wrapper_varint_field(10, 0)
    return b"\xfe" + len(body).to_bytes(4, "big") + bytes(body)


def action_from_frame(frame: bytes) -> str | None:
    if len(frame) < 5 or frame[0] != 0xFE:
        return None
    try:
        fields = parse_wrapper(frame[5:])
    except ValueError:
        return None
    value = next((v for field, wire, v in fields if field == 3 and wire == 2), None)
    return value.decode("ascii", errors="replace") if isinstance(value, bytes) else None


def decode_kline_frame(frame: bytes) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if len(frame) < 5 or frame[0] != 0xFE:
        raise ValueError("expected a full FE-framed response")
    declared_len = int.from_bytes(frame[1:5], "big")
    if declared_len != len(frame) - 5:
        raise ValueError(f"frame length mismatch: declared {declared_len}, got {len(frame) - 5}")
    wrapper = parse_wrapper(frame[5:])
    payload = next((v for field, wire, v in wrapper if field == 8 and wire == 2), None)
    if not isinstance(payload, bytes):
        raise ValueError("response frame does not contain field 8 payload")
    decoded = {k: decode_value(t, raw) for k, (t, raw) in parse_typed_map(payload).items()}
    decm = decoded.get("decm")
    blob = decoded.get("list")
    if not isinstance(decm, int) or not isinstance(blob, bytes):
        raise ValueError("response payload misses decm or list")
    metadata = {
        "action": action_from_frame(frame),
        "secucode": decoded.get("secucode"),
        "period": decoded.get("period"),
        "query_date": decoded.get("date"),
        "query_time": decoded.get("time"),
        "query_num": decoded.get("num"),
        "decm": decm,
        "volexp": decoded.get("volexp"),
        "volmul": decoded.get("volmul"),
    }
    return metadata, [_row_from_fields(fields, decm) for fields in _parse_record_list(blob)]


def _parse_record_list(blob: bytes) -> list[dict[int, int]]:
    count, off = read_varint(blob, 0)
    rows: list[dict[int, int]] = []
    for _ in range(count):
        record_len, record_start = read_varint(blob, off)
        record = blob[record_start : record_start + record_len]
        rows.append(_parse_record(record))
        off = record_start + record_len
    if off != len(blob):
        raise ValueError(f"record list has {len(blob) - off} trailing bytes")
    return rows


def _parse_record(record: bytes) -> dict[int, int]:
    off = 2
    fields: dict[int, int] = {}
    while off < len(record):
        tag, off = read_varint(record, off)
        value, off = read_varint(record, off)
        fields[tag >> 3] = value
    return fields


def _row_from_fields(fields: dict[int, int], decm: int) -> dict[str, Any]:
    row: dict[str, Any] = {"date": fields.get(1)}
    for field, name in PRICE_FIELDS.items():
        value = fields.get(field)
        row[name] = None if value is None else value / (10**decm)
    row["volume"] = fields.get(6)
    row["amount"] = fields.get(7)
    for field in range(8, 12):
        row[f"field{field}"] = fields.get(field)
    return row
