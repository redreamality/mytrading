"""回测 API 单元测试。

Feature #49: POST /api/backtest/run 提交回测任务返回 task_id
Feature #50: SSE 状态推送
Feature #52: 同一时间最多 1 个回测任务
Feature #55: 数据同步期间拒绝提交
"""
from __future__ import annotations

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app
from web.backend.services import backtest_service, data_service


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.fixture(autouse=True)
def _reset_state():
    """每个测试前重置全局状态。"""
    backtest_service._reset_task()
    data_service.set_sync_status(False)
    yield
    backtest_service._reset_task()
    data_service.set_sync_status(False)


VALID_REQUEST = {
    "strategy": "bbi_kdj",
    "start_date": "2024-01-01",
    "end_date": "2024-06-30",
    "initial_capital": 100000.0,
    "max_positions": 5,
    "position_size": 0.2,
    "holding_days": 5,
}


class TestSubmitBacktest:
    """Feature #49: POST /api/backtest/run 提交回测任务。"""

    @pytest.mark.asyncio
    async def test_submit_returns_200(self, client):
        """提交合法请求返回 200。"""
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_submit_returns_task_id(self, client):
        """返回响应包含 task_id 和 status=pending。"""
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        data = resp.json()
        assert "task_id" in data
        assert len(data["task_id"]) == 36  # UUID v4 format
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_submit_with_defaults(self, client):
        """只提供必填字段也能成功提交。"""
        minimal = {
            "strategy": "bbi_kdj",
            "start_date": "2024-01-01",
            "end_date": "2024-06-30",
        }
        resp = await client.post("/api/backtest/run", json=minimal)
        assert resp.status_code == 200
        data = resp.json()
        assert "task_id" in data

    @pytest.mark.asyncio
    async def test_submit_missing_strategy_returns_422(self, client):
        """缺少 strategy 字段返回 422。"""
        resp = await client.post(
            "/api/backtest/run",
            json={"start_date": "2024-01-01", "end_date": "2024-06-30"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_submit_missing_dates_returns_422(self, client):
        """缺少日期字段返回 422。"""
        resp = await client.post(
            "/api/backtest/run",
            json={"strategy": "bbi_kdj"},
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_submit_invalid_capital_returns_422(self, client):
        """初始资金 <= 0 返回 422。"""
        req = {**VALID_REQUEST, "initial_capital": -1}
        resp = await client.post("/api/backtest/run", json=req)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_submit_invalid_position_size_returns_422(self, client):
        """仓位比例超出范围返回 422。"""
        req = {**VALID_REQUEST, "position_size": 1.5}
        resp = await client.post("/api/backtest/run", json=req)
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_submit_invalid_holding_days_returns_422(self, client):
        """持仓天数 < 1 返回 422。"""
        req = {**VALID_REQUEST, "holding_days": 0}
        resp = await client.post("/api/backtest/run", json=req)
        assert resp.status_code == 422


class TestDuplicateSubmit:
    """Feature #52: 同一时间最多 1 个回测任务。"""

    @pytest.mark.asyncio
    async def test_duplicate_submit_returns_409(self, client, monkeypatch):
        """第二次提交返回 409。"""
        import time

        # Mock 回测执行函数使其慢速运行，确保任务保持在 running 状态
        def slow_execute(request):
            time.sleep(5)
            return {"mock": True}

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", slow_execute,
        )

        resp1 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp1.status_code == 200

        # 等一小段时间让任务进入 running 状态
        import asyncio
        await asyncio.sleep(0.1)

        resp2 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp2.status_code == 409
        body = resp2.json()
        assert body["code"] == "BACKTEST_RUNNING"
        assert "回测任务正在运行" in body["message"]

    @pytest.mark.asyncio
    async def test_can_submit_after_task_completes(self, client):
        """任务完成后可以再次提交。"""
        resp1 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp1.status_code == 200

        # 等待任务完成
        import asyncio
        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        resp2 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp2.status_code == 200


class TestSyncBlocking:
    """Feature #55: 数据同步期间拒绝提交。"""

    @pytest.mark.asyncio
    async def test_sync_in_progress_returns_409(self, client):
        """数据同步中提交返回 409。"""
        data_service.set_sync_status(True)
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 409
        body = resp.json()
        assert body["code"] == "DATA_SYNCING"
        assert "数据同步中" in body["message"]

    @pytest.mark.asyncio
    async def test_not_syncing_allows_submit(self, client):
        """未同步时可以正常提交。"""
        data_service.set_sync_status(False)
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200


class TestBacktestStatusSSE:
    """Feature #50: SSE 状态推送。"""

    @pytest.mark.asyncio
    async def test_status_endpoint_returns_sse(self, client):
        """SSE 端点返回 text/event-stream 内容类型。"""
        # 先提交一个任务
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        task_id = resp.json()["task_id"]

        # 请求 SSE 端点
        sse_resp = await client.get(f"/api/backtest/status/{task_id}")
        assert sse_resp.status_code == 200
        content_type = sse_resp.headers.get("content-type", "")
        assert "text/event-stream" in content_type

    @pytest.mark.asyncio
    async def test_status_invalid_task_id_returns_404(self, client):
        """无效的 task_id 返回 404。"""
        resp = await client.get("/api/backtest/status/invalid-task-id")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_sse_body_contains_status_event(self, client):
        """SSE 响应体包含 status 事件。"""
        # 先提交一个任务
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        task_id = resp.json()["task_id"]

        # 请求 SSE 端点
        sse_resp = await client.get(f"/api/backtest/status/{task_id}")
        body = sse_resp.text
        assert "event: status" in body
