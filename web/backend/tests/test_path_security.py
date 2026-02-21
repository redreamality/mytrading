# ABOUTME: 路径安全单元测试，验证文件操作路径限制和路径穿越攻击防护。
"""路径安全单元测试。

Feature #140: 文件操作路径限制
- 所有服务层文件操作路径都在 data/、configs/、output/ 下
- 路径穿越攻击被正确阻止
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from web.backend.exceptions import NotFoundError
from web.backend.services import backtest_service


class TestPathTraversalService:
    """Feature #140: 服务层路径穿越攻击防护。"""

    def test_dotdot_result_id_stays_in_output(self, tmp_path, monkeypatch):
        """result_id 含 .. 时实际路径仍在 output/backtest 下。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        # 即使 result_id 含 ..，resolve 后文件在 output 外不存在，应该 404
        with pytest.raises(NotFoundError):
            backtest_service.get_backtest_result("..%2F..%2Fetc%2Fpasswd")

    def test_dotdot_delete_stays_in_output(self, tmp_path, monkeypatch):
        """delete 含 .. 时不应删除外部文件。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        # 在项目根目录创建一个文件
        secret = tmp_path / "secret.txt"
        secret.write_text("sensitive data")

        # 尝试删除，应该 404（在 output/backtest/ 下找不到）
        with pytest.raises(NotFoundError):
            backtest_service.delete_backtest_record("../secret")

        # 原文件不应被删除
        assert secret.exists()

    def test_result_id_only_matches_output_dir(self, tmp_path, monkeypatch):
        """result_id 只能匹配 output/backtest/ 下的文件。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )

        # 在其他位置创建同名文件
        other_dir = tmp_path / "data"
        other_dir.mkdir()
        (other_dir / "test_result.json").write_text(json.dumps({"data": "other"}))

        # service 应该找不到（只看 output/backtest/）
        with pytest.raises(NotFoundError):
            backtest_service.get_backtest_result("test_result")


class TestPathRestriction:
    """Feature #140: 服务层文件操作路径限制验证。"""

    def test_backtest_output_dir_is_within_project(self):
        """回测输出目录 output/backtest 路径在项目根目录内，未逃逸到上级目录。"""
        project_root = backtest_service._get_project_root()
        output_dir = project_root / "output" / "backtest"
        # output_dir 应以 project_root 为前缀
        assert str(output_dir).startswith(str(project_root))

    def test_get_result_only_reads_from_output(self, tmp_path, monkeypatch):
        """get_backtest_result 忽略 output/backtest 外的文件，即使 result_id 匹配文件名。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )

        # 在 output/backtest 外创建文件
        secret = tmp_path / "secret.json"
        secret.write_text(json.dumps({"secret": "data"}))

        # 不应能通过 service 读取 output/backtest 外的文件
        with pytest.raises(NotFoundError):
            backtest_service.get_backtest_result("secret")

    def test_get_result_reads_from_correct_dir(self, tmp_path, monkeypatch):
        """在 output/backtest 中放置合法 JSON 时，get_backtest_result 正确读取并返回数据。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        output_dir.mkdir(parents=True)
        (output_dir / "valid_result.json").write_text(json.dumps({
            "result_id": "valid_result",
            "strategy": "test",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
        }))

        result = backtest_service.get_backtest_result("valid_result")
        assert result["result_id"] == "valid_result"

    def test_history_only_reads_from_output_backtest(self, tmp_path, monkeypatch):
        """get_backtest_history 只扫描 output/backtest/ 目录，其他位置的 JSON 不会被列出。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )

        # 在 output 外创建 JSON 文件
        (tmp_path / "other.json").write_text(json.dumps({"data": "other"}))

        # 历史列表应该为空（output/backtest/ 不存在）
        records = backtest_service.get_backtest_history()
        assert records == []

    def test_delete_only_deletes_from_output_backtest(self, tmp_path, monkeypatch):
        """delete_backtest_record 不会删除 output/backtest/ 以外的文件，即使 result_id 匹配。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )

        # 在 tmp_path 根下创建文件
        safe_file = tmp_path / "important.txt"
        safe_file.write_text("important data")

        # 尝试删除不在 output/backtest/ 下的 ID
        with pytest.raises(NotFoundError):
            backtest_service.delete_backtest_record("important")

        # 文件应该仍然存在
        assert safe_file.exists()
