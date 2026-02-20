# ABOUTME: 回测结果 JSON 文件迁移脚本单元测试，验证缺失字段补充和旧格式兼容。
"""回测结果 JSON 文件迁移脚本单元测试。

Feature #114: 历史回测 JSON 文件迁移
- 补充 result_id（从文件名推断）
- 扁平化 start_date/end_date（从 period 提取）
- 确保 equity_curve 字段存在（默认 []）
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.migrate_backtest_results import migrate_backtest_json, migrate_all


class TestMigrateBacktestJson:
    """单个文件迁移测试。"""

    def test_missing_equity_curve_added(self, tmp_path: Path):
        """缺失 equity_curve 的文件被正确补充。"""
        filepath = tmp_path / "test_result.json"
        filepath.write_text(json.dumps({
            "result_id": "test_result",
            "strategy": "bbi_kdj",
            "start_date": "2024-01-01",
            "end_date": "2024-06-30",
            "metrics": {"total_return": 0.15},
        }))

        modified = migrate_backtest_json(filepath)
        assert modified is True

        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert "equity_curve" in data
        assert data["equity_curve"] == []

    def test_missing_result_id_added_from_filename(self, tmp_path: Path):
        """缺失 result_id 的文件从文件名推断补充。"""
        filepath = tmp_path / "bbi_kdj_2024-01-01_2024-06-30.json"
        filepath.write_text(json.dumps({
            "strategy": "bbi_kdj",
            "start_date": "2024-01-01",
            "end_date": "2024-06-30",
            "metrics": {},
            "equity_curve": [],
        }))

        modified = migrate_backtest_json(filepath)
        assert modified is True

        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert data["result_id"] == "bbi_kdj_2024-01-01_2024-06-30"

    def test_period_format_flattened(self, tmp_path: Path):
        """period 嵌套格式被正确扁平化。"""
        filepath = tmp_path / "old_format.json"
        filepath.write_text(json.dumps({
            "result_id": "old_format",
            "strategy": "bbi_kdj",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
            "equity_curve": [],
        }))

        modified = migrate_backtest_json(filepath)
        assert modified is True

        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-06-30"
        # period 字段保留（向后兼容）
        assert data["period"]["start"] == "2024-01-01"

    def test_complete_file_not_modified(self, tmp_path: Path):
        """已有完整字段的文件不被修改。"""
        filepath = tmp_path / "complete.json"
        original_data = {
            "result_id": "complete",
            "strategy": "bbi_kdj",
            "start_date": "2024-01-01",
            "end_date": "2024-06-30",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {"total_return": 0.15},
            "equity_curve": [["2024-01-02", 100000.0]],
        }
        filepath.write_text(json.dumps(original_data))

        modified = migrate_backtest_json(filepath)
        assert modified is False

    def test_all_missing_fields_fixed_together(self, tmp_path: Path):
        """同时缺失多个字段的文件一次性修复。"""
        filepath = tmp_path / "bbi_kdj_2024-01-01_2024-06-30.json"
        filepath.write_text(json.dumps({
            "strategy": "bbi_kdj",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
        }))

        modified = migrate_backtest_json(filepath)
        assert modified is True

        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert data["result_id"] == "bbi_kdj_2024-01-01_2024-06-30"
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-06-30"
        assert data["equity_curve"] == []

    def test_corrupted_json_skipped(self, tmp_path: Path):
        """损坏的 JSON 文件被跳过（不崩溃）。"""
        filepath = tmp_path / "corrupted.json"
        filepath.write_text("NOT VALID JSON {{{")

        modified = migrate_backtest_json(filepath)
        assert modified is False


class TestMigrateAll:
    """批量迁移测试。"""

    def test_migrate_all_counts(self, tmp_path: Path):
        """migrate_all 返回正确的计数。"""
        backtest_dir = tmp_path / "output" / "backtest"
        backtest_dir.mkdir(parents=True)

        # 需要迁移的文件
        (backtest_dir / "old1.json").write_text(json.dumps({
            "strategy": "bbi_kdj",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
        }))
        # 完整文件
        (backtest_dir / "complete.json").write_text(json.dumps({
            "result_id": "complete",
            "strategy": "bbi_kdj",
            "start_date": "2024-01-01",
            "end_date": "2024-06-30",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
            "equity_curve": [],
        }))
        # 损坏文件
        (backtest_dir / "bad.json").write_text("NOT JSON")

        total, migrated = migrate_all(backtest_dir)
        assert total == 3
        assert migrated == 1

    def test_migrate_all_empty_dir(self, tmp_path: Path):
        """空目录返回 (0, 0)。"""
        backtest_dir = tmp_path / "empty"
        backtest_dir.mkdir()

        total, migrated = migrate_all(backtest_dir)
        assert total == 0
        assert migrated == 0

    def test_migrate_all_nonexistent_dir(self, tmp_path: Path):
        """不存在的目录返回 (0, 0)。"""
        total, migrated = migrate_all(tmp_path / "nonexistent")
        assert total == 0
        assert migrated == 0
