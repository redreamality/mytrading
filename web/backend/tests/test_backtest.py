# ABOUTME: 回测 API 单元测试，覆盖提交/SSE/重复提交/同步阻断/历史列表/删除/损坏文件/结果详情/对比/equity_curve/数据预检查/中文错误功能。
"""回测 API 单元测试。

Feature #49: POST /api/backtest/run 提交回测任务返回 task_id
Feature #50: SSE 状态推送
Feature #52: 同一时间最多 1 个回测任务
Feature #55: 数据同步期间拒绝提交
Feature #56-58: 回测历史列表 (GET /api/backtest/history)
Feature #59: 删除回测记录 (DELETE /api/backtest/{result_id})
Feature #61: 损坏 JSON 文件标记
Feature #62: 回测结果详情 (GET /api/backtest/{result_id}/result)
Feature #69: 回测结果对比 (POST /api/backtest/compare)
Feature #108: equity_curve 保存到结果文件验证
Feature #109: 扁平化 start_date/end_date 字段验证
Feature #110: result_id 兼容处理验证
Feature #128: 无交易数据返回 HTTP 422 验证
Feature #129: SSE failed 中文错误信息验证
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app
from web.backend.services import backtest_service, data_service

# 保存真实的 _check_data_available 引用，供需要测试数据预检查的测试使用
_real_check_data_available = backtest_service._check_data_available


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.fixture(autouse=True)
def _reset_state(monkeypatch):
    """每个测试前重置全局状态。"""
    backtest_service._reset_task()
    data_service.set_sync_status(False)
    # Feature #128: 默认跳过数据预检查，避免依赖真实文件系统
    monkeypatch.setattr(backtest_service, "_check_data_available", lambda: None)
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


def _mock_execute(request):
    """模拟回测执行，返回含基本 metrics 的成功结果（不含 equity_curve）。"""
    return {
        "strategy": request.strategy,
        "metrics": {"total_return": 0.15, "total_trades": 10},
    }


class TestBacktestResultSave:
    """Feature #53: 回测完成后结果自动保存。"""

    @pytest.mark.asyncio
    async def test_completed_task_has_result_id(self, client, monkeypatch):
        """完成后状态事件包含 result_id。"""
        import asyncio

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", _mock_execute,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        resp.json()["task_id"]

        # 等待任务完成
        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        assert backtest_service._current_task is not None
        assert backtest_service._current_task["status"] == "completed"
        assert backtest_service._current_task.get("result_id") is not None
        assert "bbi_kdj" in backtest_service._current_task["result_id"]

    @pytest.mark.asyncio
    async def test_result_file_created(self, client, monkeypatch):
        """output/backtest/ 目录生成 JSON 文件。"""
        import asyncio
        import json
        from pathlib import Path

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", _mock_execute,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        resp.json()["task_id"]

        # 等待任务完成
        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        result_id = backtest_service._current_task["result_id"]
        output_dir = Path(__file__).parents[3] / "output" / "backtest"
        filepath = output_dir / f"{result_id}.json"
        assert filepath.exists()

        # 验证文件内容
        data = json.loads(filepath.read_text(encoding="utf-8"))
        assert data["result_id"] == result_id
        assert data["strategy"] == "bbi_kdj"

    @pytest.mark.asyncio
    async def test_result_file_name_format(self, client, monkeypatch):
        """文件名格式正确: {strategy}_{start}_{end}。"""
        import asyncio

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", _mock_execute,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        resp.json()["task_id"]

        # 等待任务完成
        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        result_id = backtest_service._current_task["result_id"]
        assert result_id == "bbi_kdj_2024-01-01_2024-06-30"


class TestBacktestIntegration:
    """Feature #96: 回测 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_submit_returns_task_id(self, client):
        """POST /api/backtest/run 返回 task_id。"""
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200
        data = resp.json()
        assert "task_id" in data
        assert len(data["task_id"]) == 36

    @pytest.mark.asyncio
    async def test_status_sse_endpoint(self, client):
        """GET /api/backtest/status/{task_id} 返回 SSE 流。"""
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        task_id = resp.json()["task_id"]
        sse_resp = await client.get(f"/api/backtest/status/{task_id}")
        assert sse_resp.status_code == 200
        assert "text/event-stream" in sse_resp.headers.get("content-type", "")

    @pytest.mark.asyncio
    async def test_duplicate_submit_409(self, client, monkeypatch):
        """重复提交返回 409。"""
        import asyncio
        import time

        def slow_execute(request):
            time.sleep(5)
            return {"mock": True}

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", slow_execute,
        )

        resp1 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp1.status_code == 200
        await asyncio.sleep(0.1)
        resp2 = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp2.status_code == 409

    @pytest.mark.asyncio
    async def test_result_saved_to_output(self, client, monkeypatch):
        """回测完成后结果保存到 output/backtest/。"""
        import asyncio
        from pathlib import Path

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", _mock_execute,
        )

        await client.post("/api/backtest/run", json=VALID_REQUEST)

        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        assert backtest_service._current_task["status"] == "completed"
        result_id = backtest_service._current_task["result_id"]
        output_dir = Path(__file__).parents[3] / "output" / "backtest"
        assert (output_dir / f"{result_id}.json").exists()


# ---------------------------------------------------------------------------
# Feature #56-61: 回测历史 API 测试
# ---------------------------------------------------------------------------

def _create_backtest_file(
    output_dir: Path,
    result_id: str,
    strategy: str = "bbi_kdj",
    start_date: str = "2024-01-01",
    end_date: str = "2024-06-30",
    total_return: float = 0.15,
    max_drawdown: float = -0.05,
    generated_at: str = "2024-07-01T12:00:00",
) -> Path:
    """辅助：在 output/backtest/ 创建一个合法的回测结果文件。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / f"{result_id}.json"
    data = {
        "result_id": result_id,
        "strategy": strategy,
        "period": {"start": start_date, "end": end_date},
        "metrics": {
            "total_return": total_return,
            "max_drawdown": max_drawdown,
        },
        "generated_at": generated_at,
    }
    filepath.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return filepath


class TestBacktestHistory:
    """Feature #56-58: 回测历史列表。"""

    @pytest.mark.asyncio
    async def test_history_returns_200(self, client):
        """GET /api/backtest/history 返回 200。"""
        resp = await client.get("/api/backtest/history")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_history_empty_returns_empty_list(self, client, monkeypatch):
        """output/backtest/ 为空时返回空列表。"""
        monkeypatch.setattr(
            backtest_service,
            "_get_project_root",
            lambda: Path("/tmp/_nonexistent_backtest_test_"),
        )
        resp = await client.get("/api/backtest/history")
        assert resp.status_code == 200
        data = resp.json()
        assert data["records"] == []
        assert data["total"] == 0

    @pytest.mark.asyncio
    async def test_history_returns_records(self, client, tmp_path, monkeypatch):
        """有回测记录时返回列表。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-06-30")

        resp = await client.get("/api/backtest/history")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["records"][0]["result_id"] == "bbi_kdj_2024-01-01_2024-06-30"
        assert data["records"][0]["strategy"] == "bbi_kdj"

    @pytest.mark.asyncio
    async def test_history_filter_by_strategy(self, client, tmp_path, monkeypatch):
        """按策略名称筛选。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_backtest_file(
            output_dir, "bbi_kdj_2024-01-01_2024-06-30", strategy="bbi_kdj",
        )
        _create_backtest_file(
            output_dir, "big_bullish_2024-01-01_2024-06-30",
            strategy="big_bullish", generated_at="2024-07-02T12:00:00",
        )

        resp = await client.get("/api/backtest/history?strategy=bbi_kdj")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["records"][0]["strategy"] == "bbi_kdj"

    @pytest.mark.asyncio
    async def test_history_sort_by_generated_at(self, client, tmp_path, monkeypatch):
        """按执行时间排序，默认最新在前。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_backtest_file(
            output_dir, "bbi_kdj_2024-01-01_2024-03-31",
            generated_at="2024-04-01T12:00:00",
        )
        _create_backtest_file(
            output_dir, "bbi_kdj_2024-01-01_2024-06-30",
            generated_at="2024-07-01T12:00:00",
        )

        resp = await client.get("/api/backtest/history")
        data = resp.json()
        assert data["total"] == 2
        # 默认 desc: 最新在前
        assert data["records"][0]["generated_at"] >= data["records"][1]["generated_at"]


class TestDeleteBacktest:
    """Feature #59: 删除回测记录。"""

    @pytest.mark.asyncio
    async def test_delete_existing_record(self, client, tmp_path, monkeypatch):
        """删除已有记录返回 200。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_backtest_file(output_dir, "to_delete_2024-01-01_2024-06-30")

        resp = await client.delete("/api/backtest/to_delete_2024-01-01_2024-06-30")
        assert resp.status_code == 200
        data = resp.json()
        assert data["deleted"] is True
        # 文件应该被删除
        assert not (output_dir / "to_delete_2024-01-01_2024-06-30.json").exists()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_returns_404(self, client, tmp_path, monkeypatch):
        """删除不存在的记录返回 404。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        resp = await client.delete("/api/backtest/nonexistent_record")
        assert resp.status_code == 404


class TestCorruptedBacktest:
    """Feature #61: 损坏的 JSON 文件。"""

    @pytest.mark.asyncio
    async def test_corrupted_json_marked(self, client, tmp_path, monkeypatch):
        """JSON 格式异常的文件标记为 is_corrupted。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "corrupted_file.json").write_text("NOT VALID JSON {{{{")

        resp = await client.get("/api/backtest/history")
        data = resp.json()
        assert data["total"] == 1
        assert data["records"][0]["is_corrupted"] is True
        assert data["records"][0]["result_id"] == "corrupted_file"

    @pytest.mark.asyncio
    async def test_corrupted_file_can_be_deleted(
        self, client, tmp_path, monkeypatch,
    ):
        """损坏的文件仍可删除。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "corrupted_file.json").write_text("NOT VALID JSON")

        resp = await client.delete("/api/backtest/corrupted_file")
        assert resp.status_code == 200
        assert not (output_dir / "corrupted_file.json").exists()


# ---------------------------------------------------------------------------
# Feature #62: 回测结果详情 API 测试
# ---------------------------------------------------------------------------

def _create_full_backtest_file(
    output_dir: Path,
    result_id: str,
    strategy: str = "bbi_kdj",
    start_date: str = "2024-01-01",
    end_date: str = "2024-06-30",
    generated_at: str = "2024-07-01T12:00:00",
) -> Path:
    """辅助：创建包含完整字段的回测结果文件（含 trades + equity_curve）。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / f"{result_id}.json"
    data = {
        "result_id": result_id,
        "strategy": strategy,
        "period": {"start": start_date, "end": end_date},
        "params": {
            "initial_capital": 100000,
            "max_positions": 5,
            "position_size": 0.2,
            "holding_days": 5,
        },
        "strategy_params": None,
        "generated_at": generated_at,
        "metrics": {
            "total_return": 0.15,
            "annualized_return": 0.16,
            "win_rate": 0.55,
            "max_drawdown": 0.12,
            "sharpe_ratio": 1.2,
            "total_trades": 2,
            "winning_trades": 1,
            "losing_trades": 1,
            "avg_return_per_trade": 0.003,
            "avg_holding_days": 4.8,
            "profit_factor": 1.6,
        },
        "trades": [
            {
                "code": "000001",
                "buy_date": "2024-01-15",
                "buy_price": 10.5,
                "sell_date": "2024-01-22",
                "sell_price": 11.2,
                "shares": 1000,
                "return": 0.067,
                "holding_days": 5,
                "exit_reason": "time_stop",
                "strategy_name": "bbi_kdj",
            },
            {
                "code": "000002",
                "buy_date": "2024-02-10",
                "buy_price": 20.0,
                "sell_date": "2024-02-15",
                "sell_price": 19.0,
                "shares": 500,
                "return": -0.05,
                "holding_days": 4,
                "exit_reason": "stop_loss",
                "strategy_name": "bbi_kdj",
            },
        ],
        "equity_curve": [
            ["2024-01-02", 100000.0],
            ["2024-01-03", 100150.0],
            ["2024-01-04", 100300.0],
        ],
    }
    filepath.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return filepath


class TestBacktestResultDetail:
    """Feature #62: GET /api/backtest/{result_id}/result 获取回测结果详情。"""

    @pytest.mark.asyncio
    async def test_get_result_returns_200(self, client, tmp_path, monkeypatch):
        """请求存在的回测结果返回 200。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/bbi_kdj_2024-01-01_2024-06-30/result",
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_result_contains_metrics(self, client, tmp_path, monkeypatch):
        """响应包含完整的 11 个指标。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/bbi_kdj_2024-01-01_2024-06-30/result",
        )
        data = resp.json()
        metrics = data["metrics"]
        assert metrics["total_return"] == 0.15
        assert metrics["annualized_return"] == 0.16
        assert metrics["win_rate"] == 0.55
        assert metrics["max_drawdown"] == 0.12
        assert metrics["sharpe_ratio"] == 1.2
        assert metrics["total_trades"] == 2
        assert metrics["winning_trades"] == 1
        assert metrics["losing_trades"] == 1
        assert metrics["profit_factor"] == 1.6

    @pytest.mark.asyncio
    async def test_get_result_contains_trades(self, client, tmp_path, monkeypatch):
        """响应包含交易明细。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/bbi_kdj_2024-01-01_2024-06-30/result",
        )
        data = resp.json()
        assert len(data["trades"]) == 2
        assert data["trades"][0]["code"] == "000001"
        assert data["trades"][1]["code"] == "000002"

    @pytest.mark.asyncio
    async def test_get_result_contains_equity_curve(
        self, client, tmp_path, monkeypatch,
    ):
        """响应包含权益曲线。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/bbi_kdj_2024-01-01_2024-06-30/result",
        )
        data = resp.json()
        assert len(data["equity_curve"]) == 3
        assert data["equity_curve"][0][0] == "2024-01-02"

    @pytest.mark.asyncio
    async def test_get_nonexistent_result_returns_404(
        self, client, tmp_path, monkeypatch,
    ):
        """请求不存在的回测结果返回 404。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        resp = await client.get("/api/backtest/nonexistent_id/result")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_corrupted_result_returns_404(
        self, client, tmp_path, monkeypatch,
    ):
        """请求损坏的 JSON 文件返回 404。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "corrupted.json").write_text("NOT VALID JSON")

        resp = await client.get("/api/backtest/corrupted/result")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Feature #69: 回测对比 API 测试
# ---------------------------------------------------------------------------

class TestBacktestCompare:
    """Feature #69: POST /api/backtest/compare 回测结果对比。"""

    @pytest.mark.asyncio
    async def test_compare_returns_200(self, client, tmp_path, monkeypatch):
        """对比 2 个有效 ID 返回 200。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "bbi_kdj_2024-01-01_2024-03-31")
        _create_full_backtest_file(
            output_dir, "big_bullish_2024-01-01_2024-06-30",
            strategy="big_bullish",
        )

        resp = await client.post("/api/backtest/compare", json={
            "result_ids": [
                "bbi_kdj_2024-01-01_2024-03-31",
                "big_bullish_2024-01-01_2024-06-30",
            ],
        })
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_compare_response_structure(self, client, tmp_path, monkeypatch):
        """响应包含 items 和 metric_keys。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "a_2024-01-01_2024-03-31")
        _create_full_backtest_file(output_dir, "b_2024-01-01_2024-06-30")

        resp = await client.post("/api/backtest/compare", json={
            "result_ids": ["a_2024-01-01_2024-03-31", "b_2024-01-01_2024-06-30"],
        })
        data = resp.json()
        assert "items" in data
        assert "metric_keys" in data
        assert len(data["items"]) == 2
        assert "total_return" in data["metric_keys"]

    @pytest.mark.asyncio
    async def test_compare_item_has_required_fields(
        self, client, tmp_path, monkeypatch,
    ):
        """每个 item 包含 result_id, strategy, metrics, equity_curve。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "a_2024-01-01_2024-03-31")
        _create_full_backtest_file(output_dir, "b_2024-01-01_2024-06-30")

        resp = await client.post("/api/backtest/compare", json={
            "result_ids": ["a_2024-01-01_2024-03-31", "b_2024-01-01_2024-06-30"],
        })
        data = resp.json()
        item = data["items"][0]
        assert "result_id" in item
        assert "strategy" in item
        assert "metrics" in item
        assert "equity_curve" in item
        assert "start_date" in item
        assert "end_date" in item

    @pytest.mark.asyncio
    async def test_compare_nonexistent_id_returns_404(
        self, client, tmp_path, monkeypatch,
    ):
        """包含不存在的 ID 返回 404。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_full_backtest_file(output_dir, "a_2024-01-01_2024-03-31")

        resp = await client.post("/api/backtest/compare", json={
            "result_ids": ["a_2024-01-01_2024-03-31", "nonexistent_id"],
        })
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_compare_less_than_2_returns_422(self, client):
        """少于 2 个 ID 返回 422。"""
        resp = await client.post("/api/backtest/compare", json={
            "result_ids": ["single_id"],
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_compare_more_than_4_returns_422(self, client):
        """超过 4 个 ID 返回 422。"""
        resp = await client.post("/api/backtest/compare", json={
            "result_ids": ["a", "b", "c", "d", "e"],
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_compare_4_items(self, client, tmp_path, monkeypatch):
        """对比 4 个结果正常返回。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        for i in range(4):
            _create_full_backtest_file(
                output_dir, f"test_{i}_2024-01-01_2024-06-30",
            )

        resp = await client.post("/api/backtest/compare", json={
            "result_ids": [
                f"test_{i}_2024-01-01_2024-06-30" for i in range(4)
            ],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 4


# ---------------------------------------------------------------------------
# Feature #108: equity_curve 生成验证
# Feature #109: 扁平化日期字段验证
# Feature #128: 无交易数据 422 验证
# Feature #129: SSE failed 中文错误验证
# ---------------------------------------------------------------------------

def _mock_execute_with_equity(request):
    """模拟回测执行，返回含 equity_curve + trades 的完整结果（用于 #108/#109 测试）。"""
    return {
        "strategy": request.strategy,
        "metrics": {"total_return": 0.15, "total_trades": 10},
        "trades": [],
        "equity_curve": [
            [request.start_date, 100000.0],
            [request.end_date, 115000.0],
        ],
    }


class TestEquityCurveSave:
    """Feature #108: equity_curve 保存到结果文件。"""

    @pytest.mark.asyncio
    async def test_saved_result_contains_equity_curve(
        self, client, tmp_path, monkeypatch,
    ):
        """保存的结果文件包含 equity_curve 字段。"""
        import asyncio

        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        # Feature #128: 需要创建 kline 数据目录以通过预检查
        kline_dir = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True, exist_ok=True)
        (kline_dir / "000001.csv").write_text("date,open\n")

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync",
            _mock_execute_with_equity,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200

        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        result_id = backtest_service._current_task["result_id"]
        output_dir = tmp_path / "output" / "backtest"
        filepath = output_dir / f"{result_id}.json"
        data = json.loads(filepath.read_text(encoding="utf-8"))

        assert "equity_curve" in data
        assert len(data["equity_curve"]) == 2
        assert data["equity_curve"][0][0] == "2024-01-01"

    @pytest.mark.asyncio
    async def test_saved_result_has_flat_dates(
        self, client, tmp_path, monkeypatch,
    ):
        """Feature #109: 保存的结果包含扁平化 start_date/end_date。"""
        import asyncio

        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        kline_dir = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True, exist_ok=True)
        (kline_dir / "000001.csv").write_text("date,open\n")

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync",
            _mock_execute_with_equity,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200

        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        result_id = backtest_service._current_task["result_id"]
        output_dir = tmp_path / "output" / "backtest"
        filepath = output_dir / f"{result_id}.json"
        data = json.loads(filepath.read_text(encoding="utf-8"))

        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-06-30"
        # 向后兼容: period 字段也存在
        assert data["period"]["start"] == "2024-01-01"


class TestNoDataValidation:
    """Feature #128: 无交易数据返回 422。"""

    @pytest.mark.asyncio
    async def test_no_kline_data_returns_422(self, client, tmp_path, monkeypatch):
        """无 K 线数据目录时返回 422。"""
        # 恢复真实的 _check_data_available（autouse fixture 默认 mock 为 no-op）
        monkeypatch.setattr(
            backtest_service, "_check_data_available",
            _real_check_data_available,
        )
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        # 不创建 kline 数据目录
        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 422
        body = resp.json()
        assert "无可用交易数据" in body["message"]

    @pytest.mark.asyncio
    async def test_empty_kline_dir_returns_422(self, client, tmp_path, monkeypatch):
        """K 线数据目录存在但无 CSV 文件时返回 422。"""
        monkeypatch.setattr(
            backtest_service, "_check_data_available",
            _real_check_data_available,
        )
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        kline_dir = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True, exist_ok=True)

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 422


class TestSSEChineseError:
    """Feature #129: SSE failed 中文错误信息。"""

    @pytest.mark.asyncio
    async def test_failed_task_has_chinese_error(self, client, tmp_path, monkeypatch):
        """任务失败时错误信息为中文。"""
        import asyncio

        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        kline_dir = tmp_path / "data" / "kline" / "cn-equity" / "day" / "qfq"
        kline_dir.mkdir(parents=True, exist_ok=True)
        (kline_dir / "000001.csv").write_text("date,open\n")

        def _failing_execute(request):
            raise ValueError("No kline data loaded for date range")

        monkeypatch.setattr(
            backtest_service, "_execute_backtest_sync", _failing_execute,
        )

        resp = await client.post("/api/backtest/run", json=VALID_REQUEST)
        assert resp.status_code == 200

        for _ in range(30):
            if (
                backtest_service._current_task
                and backtest_service._current_task["status"]
                in ("completed", "failed")
            ):
                break
            await asyncio.sleep(0.1)

        assert backtest_service._current_task["status"] == "failed"
        error_msg = backtest_service._current_task["error"]
        # Feature #129: 错误信息应该是中文
        assert "K 线数据" in error_msg or "数据" in error_msg


class TestGetResultCompat:
    """Feature #108/#109/#110: get_backtest_result 兼容处理。"""

    @pytest.mark.asyncio
    async def test_old_format_gets_flat_dates(self, client, tmp_path, monkeypatch):
        """旧格式文件（仅 period）自动添加 start_date/end_date。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        # 创建一个只有 period 的旧格式文件
        _create_backtest_file(output_dir, "old_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/old_2024-01-01_2024-06-30/result",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["start_date"] == "2024-01-01"
        assert data["end_date"] == "2024-06-30"

    @pytest.mark.asyncio
    async def test_old_format_gets_empty_equity_curve(
        self, client, tmp_path, monkeypatch,
    ):
        """旧格式文件缺少 equity_curve 时返回空数组。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        _create_backtest_file(output_dir, "old_2024-01-01_2024-06-30")

        resp = await client.get(
            "/api/backtest/old_2024-01-01_2024-06-30/result",
        )
        data = resp.json()
        assert data["equity_curve"] == []

    @pytest.mark.asyncio
    async def test_old_format_gets_result_id(
        self, client, tmp_path, monkeypatch,
    ):
        """Feature #110: 旧格式文件缺少 result_id 时自动补充。"""
        monkeypatch.setattr(
            backtest_service, "_get_project_root", lambda: tmp_path,
        )
        output_dir = tmp_path / "output" / "backtest"
        output_dir.mkdir(parents=True, exist_ok=True)
        # 创建一个没有 result_id 的文件
        filepath = output_dir / "no_id_test.json"
        filepath.write_text(json.dumps({
            "strategy": "test",
            "period": {"start": "2024-01-01", "end": "2024-06-30"},
            "metrics": {},
        }))

        resp = await client.get("/api/backtest/no_id_test/result")
        data = resp.json()
        assert data["result_id"] == "no_id_test"
