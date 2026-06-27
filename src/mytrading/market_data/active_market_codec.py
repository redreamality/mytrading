from __future__ import annotations


def read_varint(data: bytes, off: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while off < len(data):
        byte = data[off]
        off += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, off
        shift += 7
    raise ValueError("incomplete varint")


def encode_varint(value: int) -> bytes:
    if value < 0:
        value = (1 << 64) + value
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def parse_wrapper(body: bytes) -> list[tuple[int, int, int | bytes]]:
    fields: list[tuple[int, int, int | bytes]] = []
    off = 2
    while off < len(body):
        if body[off] == 0:
            off += 1
            continue
        tag = body[off]
        off += 1
        field = tag >> 3
        wire = tag & 7
        if wire == 0:
            value, off = read_varint(body, off)
            fields.append((field, wire, value))
        elif wire == 2:
            length, off = read_varint(body, off)
            fields.append((field, wire, body[off : off + length]))
            off += length
        else:
            raise ValueError(f"unsupported wrapper wire type {wire} at {off - 1}")
    return fields


def parse_typed_map(data: bytes) -> dict[str, tuple[int, bytes]]:
    count, off = read_varint(data, 0)
    result: dict[str, tuple[int, bytes]] = {}
    for _ in range(count):
        entry_len, pos = read_varint(data, off)
        end = pos + entry_len
        key_len, pos = read_varint(data, pos)
        key = data[pos : pos + key_len].decode("ascii", errors="replace")
        pos += key_len
        result[key] = (data[pos], data[pos + 1 : end])
        off = end
    if off != len(data):
        raise ValueError(f"typed map has {len(data) - off} trailing bytes")
    return result


def decode_value(value_type: int, raw: bytes) -> str | int | bytes:
    if value_type == 0x06:
        length, off = read_varint(raw, 0)
        return raw[off : off + length].decode("ascii", errors="replace")
    if value_type in (0x00, 0x01):
        value, _ = read_varint(raw, 0)
        return value
    if value_type == 0x0D:
        length, off = read_varint(raw, 0)
        return raw[off : off + length]
    return raw


def encode_typed_map(entries: list[tuple[str, bytes]]) -> bytes:
    out = bytearray(encode_varint(len(entries)))
    for key, encoded_value in entries:
        key_bytes = key.encode("ascii")
        entry = encode_varint(len(key_bytes)) + key_bytes + encoded_value
        out += encode_varint(len(entry)) + entry
    return bytes(out)


def typed_map_string(value: str) -> bytes:
    raw = value.encode("ascii")
    return bytes([0x06]) + encode_varint(len(raw)) + raw


def typed_map_int(value: int) -> bytes:
    return bytes([0x00]) + encode_varint(value)


def wrapper_varint_field(field: int, value: int) -> bytes:
    return encode_varint((field << 3) | 0) + encode_varint(value)


def wrapper_bytes_field(field: int, value: bytes) -> bytes:
    return encode_varint((field << 3) | 2) + encode_varint(len(value)) + value
