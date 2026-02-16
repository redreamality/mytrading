"""E2E test: verify `mytrading web` starts, serves HTTP, and can be stopped.

This test spawns a real server process and makes HTTP requests to it.
Covers Feature #1 validation steps 1-4.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

import pytest
import httpx


def _find_free_port() -> int:
    """找一个空闲端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_for_server(host: str, port: int, timeout: float = 10.0) -> bool:
    """轮询等待服务器就绪"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.3)
    return False


class TestServerE2E:
    """Feature 1: 完整的服务器启停 e2e 测试"""

    @staticmethod
    def _unbuffered_env() -> dict[str, str]:
        """返回带 PYTHONUNBUFFERED=1 的环境变量，确保子进程 print 不缓冲。"""
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        return env

    def test_server_starts_and_responds(self):
        """启动 mytrading web，验证 HTTP 200，然后关闭"""
        port = _find_free_port()
        proc = subprocess.Popen(
            [sys.executable, "-m", "mytrading", "web", "--port", str(port), "--no-open"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self._unbuffered_env(),
        )
        try:
            # 等待服务就绪
            assert _wait_for_server("127.0.0.1", port), \
                f"Server did not start on port {port} within timeout"

            # Step 4: 验证 HTTP 200
            resp = httpx.get(f"http://127.0.0.1:{port}/", timeout=5.0)
            assert resp.status_code == 200

            # 验证 /api/health 也正常
            resp_health = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=5.0)
            assert resp_health.status_code == 200
            assert resp_health.json()["status"] == "ok"

        finally:
            proc.terminate()
            proc.wait(timeout=10)

    def test_server_stdout_contains_url_and_hint(self):
        """Step 2 & 3: 验证终端输出包含访问地址和关闭方式"""
        port = _find_free_port()
        proc = subprocess.Popen(
            [sys.executable, "-m", "mytrading", "web", "--port", str(port), "--no-open"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self._unbuffered_env(),
        )
        try:
            assert _wait_for_server("127.0.0.1", port)
        finally:
            proc.terminate()
            stdout, stderr = proc.communicate(timeout=10)

        # 合并 stdout + stderr 检查（print 输出在 stdout，uvicorn 日志在 stderr）
        combined = stdout + stderr

        # Step 2: 输出包含访问地址
        assert f"http://127.0.0.1:{port}" in combined
        # Step 3: 输出包含关闭方式（CLI print "Ctrl+C" 或 uvicorn 的 "CTRL+C"）
        assert "Ctrl+C" in combined or "CTRL+C" in combined

    def test_graceful_shutdown_no_traceback(self):
        """Feature #5: Ctrl+C 优雅关闭，无 Traceback 输出且端口释放。

        Windows 上使用 CTRL_BREAK_EVENT / terminate，
        Unix 上使用 SIGINT。
        """
        port = _find_free_port()
        proc = subprocess.Popen(
            [sys.executable, "-m", "mytrading", "web", "--port", str(port), "--no-open"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self._unbuffered_env(),
        )
        try:
            assert _wait_for_server("127.0.0.1", port), \
                f"Server did not start on port {port} within timeout"

            # 发送终止信号
            if sys.platform == "win32":
                proc.terminate()
            else:
                import signal
                proc.send_signal(signal.SIGINT)

            stdout, stderr = proc.communicate(timeout=15)
            combined = stdout + stderr

            # 验证无 Traceback 输出
            assert "Traceback" not in combined, \
                f"关闭时出现 Traceback:\n{combined}"

            # 验证端口释放
            time.sleep(0.5)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                try:
                    s.bind(("127.0.0.1", port))
                    port_free = True
                except OSError:
                    port_free = False
            assert port_free, f"端口 {port} 未释放"

        except Exception:
            proc.terminate()
            proc.wait(timeout=10)
            raise
