from __future__ import annotations

import os
import socket
import time
from pathlib import Path
from typing import Any, Sequence

from mytrading.market_data.active_market_protocol import (
    action_from_frame,
    build_kline_query_frame,
    decode_kline_frame,
)


AUTH_FRAME_ENV = "MYTRADING_0AMV_AUTH_FRAME"
DEFAULT_REMOTES = ("43.144.170.115", "43.144.170.164")
DEFAULT_PORT = 8081


def resolve_auth_frame(path: Path | str | None = None) -> Path:
    candidates: list[Path] = []
    if path:
        candidates.append(Path(path))
    env_path = os.environ.get(AUTH_FRAME_ENV, "").strip()
    if env_path:
        candidates.append(Path(env_path))
    repo_root = Path(__file__).resolve().parents[3]
    candidates.append(
        repo_root.parent
        / "study0AMV"
        / "captures"
        / "pcapdroid_0amv_kline_20260624_frames"
        / "client_to_server_001_ez08.auth.connect8.bin"
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(f"0AMV auth frame not found; set {AUTH_FRAME_ENV} or pass --auth-frame. searched={searched}")


def normalize_remotes(remotes: str | Sequence[str] | None = None) -> list[str]:
    if remotes is None:
        return list(DEFAULT_REMOTES)
    if isinstance(remotes, str):
        values = [item.strip() for item in remotes.split(",") if item.strip()]
    else:
        values = [str(item).strip() for item in remotes if str(item).strip()]
    if not values:
        raise ValueError("at least one remote candidate is required")
    return values


def connect_and_auth(
    *,
    auth_frame: Path | str | None,
    remotes: str | Sequence[str] | None,
    port: int,
    connect_timeout: float,
    auth_timeout: float,
) -> tuple[socket.socket, str, list[str | None]]:
    auth_bytes = resolve_auth_frame(auth_frame).read_bytes()
    errors: list[str] = []
    for remote in normalize_remotes(remotes):
        try:
            sock = socket.create_connection((remote, port), timeout=connect_timeout)
            sock.sendall(auth_bytes)
            frames = _recv_frames(sock, auth_timeout)
            actions = [action_from_frame(frame) for frame in frames]
            if "ez08.auth.connect" in actions:
                return sock, remote, actions
            sock.close()
            errors.append(f"{remote}: unexpected auth actions={actions}")
        except OSError as exc:
            errors.append(f"{remote}: {exc}")
    raise RuntimeError("no remote candidate authenticated: " + "; ".join(errors))


def query_kline(sock: socket.socket, *, seq: int, date: int, num: int, timeout: float) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    sock.sendall(build_kline_query_frame(seq=seq, date=date, num=num))
    frame, actions = _recv_until_action(sock, target_action="ez08.zntr.hq.kline.p", seconds=timeout)
    if frame is None:
        raise RuntimeError(f"kline response not found; received actions={actions}")
    return decode_kline_frame(frame)


def _recv_frames(sock: socket.socket, seconds: float) -> list[bytes]:
    deadline = time.monotonic() + seconds
    buffer = b""
    frames: list[bytes] = []
    while time.monotonic() < deadline:
        sock.settimeout(max(0.1, min(0.5, deadline - time.monotonic())))
        try:
            chunk = sock.recv(65535)
        except TimeoutError:
            continue
        if not chunk:
            break
        buffer += chunk
        parsed, buffer = _split_frames(buffer)
        frames.extend(parsed)
    return frames


def _recv_until_action(sock: socket.socket, *, target_action: str, seconds: float) -> tuple[bytes | None, list[str | None]]:
    deadline = time.monotonic() + seconds
    buffer = b""
    actions: list[str | None] = []
    while time.monotonic() < deadline:
        sock.settimeout(max(0.1, min(0.5, deadline - time.monotonic())))
        try:
            chunk = sock.recv(65535)
        except TimeoutError:
            continue
        if not chunk:
            break
        buffer += chunk
        parsed, buffer = _split_frames(buffer)
        for frame in parsed:
            action = action_from_frame(frame)
            actions.append(action)
            if action == target_action:
                return frame, actions
    return None, actions


def _split_frames(buffer: bytes) -> tuple[list[bytes], bytes]:
    frames: list[bytes] = []
    off = 0
    while off + 5 <= len(buffer):
        if buffer[off] != 0xFE:
            next_off = buffer.find(b"\xfe", off + 1)
            if next_off < 0:
                return frames, b""
            off = next_off
        size = int.from_bytes(buffer[off + 1 : off + 5], "big")
        total = 5 + size
        if size <= 0 or off + total > len(buffer):
            break
        frames.append(buffer[off : off + total])
        off += total
    return frames, buffer[off:]
