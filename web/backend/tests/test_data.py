"""数据同步状态 API 测试。"""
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
