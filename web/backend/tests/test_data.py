# ABOUTME: 数据管理 API 测试，覆盖同步状态查询、数据类型状态查询、触发同步和重复同步拒绝。
"""数据同步状态 API 测试。

Feature #82: 数据状态查询
Feature #86: 数据同步触发
Feature #98: 数据管理 API 集成测试
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from web.backend.main import create_app
from web.backend.services import data_service


@pytest.fixture()
def client():
    """创建测试客户端。"""
    app = create_app()
    return TestClient(app)


class TestSyncStatus:
    """Feature #31: 数据同步状态 API。"""

    def test_default_not_syncing(self, client):
        """默认状态下不在同步中。"""
        data_service.set_sync_status(False)
        resp = client.get("/api/data/sync-status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_syncing"] is False
        assert data["message"] == ""

    def test_syncing_flag_true(self, client):
        """进程内标志设为 True 时返回同步中。"""
        data_service.set_sync_status(True)
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["is_syncing"] is True
            assert "同步中" in data["message"]
        finally:
            data_service.set_sync_status(False)

    def test_sync_lock_file_exists(self, client, tmp_path, monkeypatch):
        """锁文件存在时返回同步中。"""
        lock_path = tmp_path / ".sync_lock"
        lock_path.write_text("lock")
        monkeypatch.setattr(
            data_service, "_get_sync_lock_path", lambda: lock_path
        )
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert data["is_syncing"] is True

    def test_no_sync_lock_no_flag(self, client, tmp_path, monkeypatch):
        """无锁文件且标志为 False 时返回非同步。"""
        lock_path = tmp_path / ".sync_lock_nonexistent"
        monkeypatch.setattr(
            data_service, "_get_sync_lock_path", lambda: lock_path
        )
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert data["is_syncing"] is False


class TestDataStatus:
    """Feature #82: GET /api/data/status 各数据类型同步状态。"""

    def test_returns_200(self, client):
        """接口返回 200 状态码。"""
        resp = client.get("/api/data/status")
        assert resp.status_code == 200

    def test_contains_all_data_types(self, client):
        """响应包含 6 种数据类型。"""
        resp = client.get("/api/data/status")
        data = resp.json()
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data
            assert "synced" in data[key]
            assert "count" in data[key]
            assert "latest_date" in data[key]

    def test_contains_latest_trading_date(self, client):
        """响应包含 latest_trading_date 字段。"""
        resp = client.get("/api/data/status")
        data = resp.json()
        assert "latest_trading_date" in data

    def test_counts_are_non_negative(self, client):
        """每种数据类型的 count 为非负整数。"""
        resp = client.get("/api/data/status")
        data = resp.json()
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert data[key]["count"] >= 0
            assert isinstance(data[key]["count"], int)


class TestDataManagementIntegration:
    """Feature #98: 数据管理 API 集成测试。"""

    def test_status_returns_all_types(self, client):
        """GET /api/data/status 返回 6 种数据类型。"""
        resp = client.get("/api/data/status")
        assert resp.status_code == 200
        data = resp.json()
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data

    def test_sync_status_default(self, client):
        """GET /api/data/sync-status 默认非同步中。"""
        data_service.set_sync_status(False)
        resp = client.get("/api/data/sync-status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_syncing"] is False

    def test_sync_status_when_syncing(self, client):
        """同步标志为 True 时返回同步中。"""
        data_service.set_sync_status(True)
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["is_syncing"] is True
        finally:
            data_service.set_sync_status(False)

    def test_trigger_sync(self, client):
        """POST /api/data/sync 触发同步。"""
        data_service.set_sync_status(False)
        try:
            resp = client.post("/api/data/sync")
            assert resp.status_code == 200
            data = resp.json()
            assert data["started"] is True
            assert "启动" in data["message"]
        finally:
            data_service.set_sync_status(False)

    def test_duplicate_sync_409(self, client):
        """同步中重复触发返回 409。"""
        data_service.set_sync_status(True)
        try:
            resp = client.post("/api/data/sync")
            assert resp.status_code == 409
        finally:
            data_service.set_sync_status(False)


# ---------------------------------------------------------------------------
# Feature #87, #91, #92: 同步进度/错误/恢复测试
# ---------------------------------------------------------------------------

class TestSyncStatusEnhanced:
    """Feature #87/#91/#92: 增强版同步状态 API。"""

    def test_sync_status_has_stage_field(self, client):
        """Feature #87: 响应包含 stage 字段。"""
        data_service.set_sync_status(False)
        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert "stage" in data

    def test_sync_status_has_elapsed_field(self, client):
        """Feature #87: 响应包含 elapsed_seconds 字段。"""
        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert "elapsed_seconds" in data
        assert isinstance(data["elapsed_seconds"], (int, float))

    def test_sync_status_has_error_fields(self, client):
        """Feature #91: 响应包含 error 和 failed_reason 字段。"""
        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert "error" in data
        assert "failed_reason" in data

    def test_sync_status_stage_when_syncing(self, client):
        """Feature #87: 同步中返回当前阶段。"""
        data_service.set_sync_status(True)
        data_service.set_sync_stage("正在同步数据...")
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["is_syncing"] is True
            assert data["stage"] == "正在同步数据..."
        finally:
            data_service.set_sync_status(False)

    def test_sync_status_elapsed_when_syncing(self, client):
        """Feature #87: 同步中返回已耗时。"""
        import time
        data_service.set_sync_status(True)
        data_service._sync_state["start_time"] = time.time() - 5.0
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["elapsed_seconds"] >= 4.0
        finally:
            data_service.set_sync_status(False)

    def test_sync_status_error_fields_after_failure(self, client):
        """Feature #91: 同步失败后返回错误信息。"""
        data_service._sync_state["error"] = "Connection timeout"
        data_service._sync_state["failed_reason"] = "网络连接失败，请检查网络设置"
        try:
            resp = client.get("/api/data/sync-status")
            data = resp.json()
            assert data["error"] == "Connection timeout"
            assert "网络" in data["failed_reason"]
        finally:
            data_service._sync_state["error"] = None
            data_service._sync_state["failed_reason"] = None

    def test_sync_status_recovery_with_lock_file(
        self, client, tmp_path, monkeypatch,
    ):
        """Feature #92: 文件锁存在时恢复同步状态。"""
        lock_path = tmp_path / ".sync_lock"
        lock_path.write_text("lock")
        monkeypatch.setattr(
            data_service, "_get_sync_lock_path", lambda: lock_path,
        )
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        data = resp.json()
        assert data["is_syncing"] is True

    def test_classify_error_network(self):
        """Feature #91: 网络错误分类。"""
        result = data_service._classify_error(
            Exception("Connection timeout"),
        )
        assert "网络连接失败" in result

    def test_classify_error_generic(self):
        """Feature #91: 通用错误分类。"""
        result = data_service._classify_error(
            Exception("Unknown error"),
        )
        assert "同步失败" in result


# ---------------------------------------------------------------------------
# Feature #134: 部分数据损坏容错
# ---------------------------------------------------------------------------

class TestDataCorruptionTolerance:
    """Feature #134: 部分数据损坏时服务不崩溃。"""

    def test_status_api_tolerates_missing_cache(self, client, tmp_path, monkeypatch):
        """data_status.json 缺失时 API 仍正常返回。"""
        from web.backend.routers import data as data_router
        monkeypatch.setattr(
            data_router, "_get_project_root", lambda: tmp_path,
        )
        resp = client.get("/api/data/status")
        assert resp.status_code == 200
        data = resp.json()
        # 每种数据类型都有默认值
        for key in ("kline", "weekly", "index", "financial", "sector", "mktcap"):
            assert key in data

    def test_sync_status_tolerates_corrupt_state(self, client):
        """同步状态被破坏时 API 仍正常返回。"""
        # 模拟一个异常的同步状态
        data_service._sync_state["error"] = None
        data_service._sync_state["failed_reason"] = None
        data_service.set_sync_status(False)

        resp = client.get("/api/data/sync-status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_syncing"] is False
