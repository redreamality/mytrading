import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/research"))
import stock_research as stock


def cli(monkeypatch, script, after=None):
    run = subprocess.run
    monkeypatch.setattr(stock.shutil, "which", lambda _: sys.executable)

    def launch(cmd, **kwargs):
        result = Path(cmd[cmd.index("-o") + 1])
        proc = run([sys.executable, "-c", script, str(result)], **kwargs)
        if after:
            after(result)
        return proc

    monkeypatch.setattr(stock.subprocess, "run", launch)


def test_research_uses_configured_provider_and_keeps_isolation(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setenv("FEISHU_WEBHOOK", "private-value")
    monkeypatch.setattr(stock.shutil, "which", lambda _: "codex")

    def launch(cmd, *, cwd, env, input, timeout, capture_output):
        assert "--ignore-user-config" not in cmd
        assert not any("model_provider" in arg for arg in cmd)
        assert env["CODEX_HOME"] == str(tmp_path) and "FEISHU_WEBHOOK" not in env
        assert cmd[cmd.index("--sandbox") + 1] == "read-only"
        assert {"--ephemeral", 'web_search="live"', "features.shell_tool=false"} <= set(cmd)
        assert capture_output and b"002833" in input
        result = Path(cmd[cmd.index("-o") + 1])
        assert result.parent == Path(cwd) != tmp_path
        result.write_text("ok", encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(stock.subprocess, "run", launch)
    assert stock.research_stock("2026-12-30", "002833", "弘亚数控") == "ok\n"


@pytest.mark.parametrize("reason", ["401 Unauthorized", "network unreachable", "approval required"])
def test_cli_failure_saved_per_stock(tmp_path, monkeypatch, reason):
    cli(monkeypatch, f'''
import sys
print("request id: 123")
print("Authorization: Bearer private-value", file=sys.stderr)
print("{reason}: sk-hiddenkey", file=sys.stderr)
print("x" * 5000, file=sys.stderr)
sys.exit(7)
''')
    rows, errors = stock.collect("2026-12-01", tmp_path, {"000001": "甲"}, tmp_path, generate=True)
    saved = json.loads((tmp_path / "research_link_verification.json").read_text("utf-8"))
    assert not rows and not saved["ok"] and saved["errors"] == errors
    message = errors["000001"]
    assert reason in message and "request id: 123" in message and "退出码 7" in message
    assert "stderr:" in message and "stdout:" in message
    assert "private-value" not in message and "sk-hiddenkey" not in message
    assert len(message) < 2000
    assert not (tmp_path / "research_000001.md").exists()


def test_missing_output_preserves_stdout(monkeypatch):
    cli(monkeypatch, 'print("approval denied")')
    with pytest.raises(ValueError, match="approval denied"):
        stock.research_stock("2026-12-01", "000001", "甲")


def test_timeout_survives_persistent_cleanup_error(monkeypatch, tmp_path, caplog):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("codex", 900, output=b"request 123", stderr=b"connection reset")

    def locked(folder):
        raise PermissionError("locked")

    monkeypatch.setattr(stock.tempfile, "mkdtemp", lambda **kwargs: str(tmp_path))
    monkeypatch.setattr(stock.shutil, "which", lambda _: sys.executable)
    monkeypatch.setattr(stock.subprocess, "run", timeout)
    monkeypatch.setattr(stock.shutil, "rmtree", locked)
    monkeypatch.setattr(stock.time, "sleep", lambda _: None)
    with pytest.raises(ValueError, match="超时.*connection reset.*request 123"):
        stock.research_stock("2026-12-01", "000001", "甲")
    assert "清理失败" in caplog.text


@pytest.mark.skipif(sys.platform != "win32", reason="Windows 文件句柄阻塞删除")
def test_result_handle_released_after_first_cleanup_attempt(monkeypatch):
    handles = []
    cli(monkeypatch, 'import pathlib, sys; pathlib.Path(sys.argv[1]).write_bytes(b"ok")',
        lambda result: handles.append(result.open("rb")))
    remove = stock.shutil.rmtree
    blocked = []

    def cleanup(*args, **kwargs):
        try:
            return remove(*args, **kwargs)
        except PermissionError:
            blocked.append(True)
            handles[0].close()
            raise

    monkeypatch.setattr(stock.shutil, "rmtree", cleanup)
    try:
        assert stock.research_stock("2026-12-01", "000001", "甲") == "ok\n"
        assert blocked and not Path(handles[0].name).parent.exists()
    finally:
        for handle in handles:
            handle.close()
            if Path(handle.name).parent.exists():
                remove(Path(handle.name).parent)
