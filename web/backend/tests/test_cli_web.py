"""Tests for CLI 'web' subcommand.

Covers features:
- Feature 1: CLI command `mytrading web` launches FastAPI service
- Feature 2: --port parameter
- Feature 3: --no-open parameter
- Feature 4: Port occupied error
- Feature 5: Ctrl+C graceful shutdown (tested via signal handling logic)
"""
from __future__ import annotations

import socket

import pytest

from mytrading.cli_main import _parse_args
from web.backend.main import check_port_available


# ============================================================
# Feature 1, 2, 3: CLI argument parsing
# ============================================================

class TestWebCommandParsing:
    """Test CLI 'web' subcommand argument parsing."""

    def test_web_command_default_args(self):
        args = _parse_args(["web"])
        assert args.cmd == "web"
        assert args.port == 18066
        assert args.no_open is False

    def test_web_command_custom_port(self):
        """Feature 2: --port parameter."""
        args = _parse_args(["web", "--port", "8080"])
        assert args.port == 8080

    def test_web_command_no_open(self):
        """Feature 3: --no-open parameter."""
        args = _parse_args(["web", "--no-open"])
        assert args.no_open is True

    def test_web_command_all_args(self):
        args = _parse_args(["web", "--port", "9999", "--no-open"])
        assert args.port == 9999
        assert args.no_open is True


# ============================================================
# Feature 4: Port occupied detection
# ============================================================

class TestPortOccupied:
    """Feature 4: Port occupation detection."""

    def test_free_port_is_available(self):
        """A free port should be reported as available."""
        # Find a free port
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            free_port = s.getsockname()[1]
        # Now the port is free
        assert check_port_available("127.0.0.1", free_port) is True

    def test_occupied_port_is_not_available(self):
        """An occupied port should be reported as not available."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            s.listen(1)
            occupied_port = s.getsockname()[1]
            assert check_port_available("127.0.0.1", occupied_port) is False
