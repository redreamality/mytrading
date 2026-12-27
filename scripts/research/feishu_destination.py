import os
from pathlib import Path


def webhook():
    configured = os.environ.get("SYNC_FEISHU_WEBHOOK")
    if configured or os.name != "nt":
        return configured or ""
    path = Path(os.environ["LOCALAPPDATA"]) / "mytrading" / "sync-feishu.dpapi"
    if not path.is_file():
        return ""
    import ctypes as ct
    from ctypes import wintypes

    class Blob(ct.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ct.c_void_p)]

    raw = path.read_bytes()
    buf = ct.create_string_buffer(raw)
    src, dest = Blob(len(raw), ct.addressof(buf)), Blob()
    if not ct.windll.crypt32.CryptUnprotectData(ct.byref(src), None, None, None, None, 1, ct.byref(dest)):
        raise OSError("当前 Windows 账户不能解密飞书机器人配置")
    try:
        return ct.string_at(dest.data, dest.size).decode("utf-8")
    finally:
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.data))
