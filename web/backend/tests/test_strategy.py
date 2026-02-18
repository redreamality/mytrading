"""策略配置 API 单元测试。

Feature #74: GET /api/strategies 返回所有策略配置。
Feature #78: PUT /api/strategies/{name} 保存策略配置。
Feature #97: 策略 API 集成测试。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app

_CONFIG_PATH = Path(__file__).parents[3] / "configs" / "strategies.json"


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


@pytest.fixture(autouse=True)
def _backup_strategies():
    """每个测试前备份 strategies.json，测试后恢复。"""
    backup = _CONFIG_PATH.read_text(encoding="utf-8")
    yield
    _CONFIG_PATH.write_text(backup, encoding="utf-8")


class TestListStrategies:
    """GET /api/strategies 策略配置列表接口。"""

    @pytest.mark.asyncio
    async def test_returns_200(self, client):
        """接口返回 200 状态码。"""
        resp = await client.get("/api/strategies")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_returns_strategy_list(self, client):
        """返回非空的策略列表。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) > 0

    @pytest.mark.asyncio
    async def test_strategy_fields_complete(self, client):
        """每个策略包含 name、description、enabled、params 字段。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        for s in data:
            assert "name" in s
            assert "description" in s
            assert "enabled" in s
            assert "params" in s
            assert isinstance(s["params"], dict)

    @pytest.mark.asyncio
    async def test_matches_config_file(self, client):
        """策略列表与 configs/strategies.json 一致。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        api_names = {s["name"] for s in data}

        config_path = Path(__file__).parents[3] / "configs" / "strategies.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        assert api_names == set(config.keys())

    @pytest.mark.asyncio
    async def test_bbi_kdj_details(self, client):
        """bbi_kdj 策略描述包含'少妇战法'且已启用。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        bbi_kdj = next((s for s in data if s["name"] == "bbi_kdj"), None)
        assert bbi_kdj is not None
        assert bbi_kdj["enabled"] is True
        assert "少妇战法" in bbi_kdj["description"]
        assert "j_threshold" in bbi_kdj["params"]

    @pytest.mark.asyncio
    async def test_super_b1_disabled(self, client):
        """super_b1 策略应该是 disabled。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        super_b1 = next((s for s in data if s["name"] == "super_b1"), None)
        assert super_b1 is not None
        assert super_b1["enabled"] is False

    @pytest.mark.asyncio
    async def test_params_are_objects(self, client):
        """每个策略的 params 是对象。"""
        resp = await client.get("/api/strategies")
        data = resp.json()
        for s in data:
            assert isinstance(s["params"], dict)


class TestStrategySchema:
    """Feature #76: GET /api/strategies/{name}/schema 策略参数 schema。"""

    @pytest.mark.asyncio
    async def test_schema_returns_200(self, client):
        """已知策略返回 200。"""
        resp = await client.get("/api/strategies/bbi_kdj/schema")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_schema_returns_404_for_unknown(self, client):
        """未知策略返回 404。"""
        resp = await client.get("/api/strategies/nonexistent/schema")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_schema_contains_params(self, client):
        """返回包含参数列表。"""
        resp = await client.get("/api/strategies/bbi_kdj/schema")
        data = resp.json()
        assert "params" in data
        assert isinstance(data["params"], list)
        assert len(data["params"]) > 0

    @pytest.mark.asyncio
    async def test_schema_param_types_correct(self, client):
        """float/int/bool 类型推断正确。"""
        resp = await client.get("/api/strategies/big_bullish/schema")
        data = resp.json()
        param_map = {p["name"]: p for p in data["params"]}

        # up_pct_threshold = 0.04 → float
        assert param_map["up_pct_threshold"]["type"] == "float"
        # vol_lookback_n = 20 → int
        assert param_map["vol_lookback_n"]["type"] == "int"
        # require_bullish_close = true → bool
        assert param_map["require_bullish_close"]["type"] == "bool"

    @pytest.mark.asyncio
    async def test_schema_bbi_kdj_has_j_threshold(self, client):
        """bbi_kdj 包含 j_threshold 参数。"""
        resp = await client.get("/api/strategies/bbi_kdj/schema")
        data = resp.json()
        param_names = [p["name"] for p in data["params"]]
        assert "j_threshold" in param_names

    @pytest.mark.asyncio
    async def test_schema_skips_dict_params(self, client):
        """super_b1 的 B1_params（dict 类型）应被跳过。"""
        resp = await client.get("/api/strategies/super_b1/schema")
        data = resp.json()
        param_names = [p["name"] for p in data["params"]]
        assert "B1_params" not in param_names

    @pytest.mark.asyncio
    async def test_schema_response_fields(self, client):
        """响应包含 name、description、params 字段。"""
        resp = await client.get("/api/strategies/bbi_kdj/schema")
        data = resp.json()
        assert data["name"] == "bbi_kdj"
        assert "少妇战法" in data["description"]
        for p in data["params"]:
            assert "name" in p
            assert "type" in p
            assert "default" in p


class TestUpdateStrategy:
    """Feature #78: PUT /api/strategies/{name} 保存策略配置。"""

    @pytest.mark.asyncio
    async def test_update_strategy_enabled(self, client):
        """更新 enabled 字段。"""
        resp = await client.put(
            "/api/strategies/bbi_kdj",
            json={"enabled": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["enabled"] is False

    @pytest.mark.asyncio
    async def test_update_strategy_params(self, client):
        """合并更新参数，保留未修改的键。"""
        # 先获取原始参数
        resp = await client.get("/api/strategies")
        original = next(s for s in resp.json() if s["name"] == "bbi_kdj")
        original_params = original["params"]

        # 只修改 j_threshold
        resp = await client.put(
            "/api/strategies/bbi_kdj",
            json={"params": {"j_threshold": 99}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["params"]["j_threshold"] == 99
        # 其他参数不变
        for key in original_params:
            if key != "j_threshold":
                assert data["params"][key] == original_params[key]

    @pytest.mark.asyncio
    async def test_update_nonexistent_404(self, client):
        """不存在的策略返回 404。"""
        resp = await client.put(
            "/api/strategies/nonexistent_strategy",
            json={"enabled": True},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_update_preserves_other_keys(self, client):
        """更新后不影响其他策略。"""
        resp = await client.put(
            "/api/strategies/bbi_kdj",
            json={"enabled": False},
        )
        assert resp.status_code == 200

        # 其他策略不受影响
        resp = await client.get("/api/strategies")
        data = resp.json()
        super_b1 = next(s for s in data if s["name"] == "super_b1")
        assert super_b1["enabled"] is False  # 原本就是 False

    @pytest.mark.asyncio
    async def test_update_file_written(self, client):
        """JSON 文件确实被修改。"""
        await client.put(
            "/api/strategies/bbi_kdj",
            json={"enabled": False},
        )
        # 直接读取文件验证
        raw = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
        assert raw["bbi_kdj"]["enabled"] is False


class TestStrategyIntegration:
    """Feature #97: 策略 API 集成测试。"""

    @pytest.mark.asyncio
    async def test_list_returns_all(self, client):
        """GET /api/strategies 返回完整列表。"""
        resp = await client.get("/api/strategies")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 5  # 至少 5 个策略
        names = {s["name"] for s in data}
        assert "bbi_kdj" in names
        assert "super_b1" in names

    @pytest.mark.asyncio
    async def test_schema_returns_params(self, client):
        """GET /api/strategies/bbi_kdj/schema 返回参数 schema。"""
        resp = await client.get("/api/strategies/bbi_kdj/schema")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "bbi_kdj"
        assert len(data["params"]) > 0

    @pytest.mark.asyncio
    async def test_schema_unknown_404(self, client):
        """GET /api/strategies/unknown/schema 返回 404。"""
        resp = await client.get("/api/strategies/unknown/schema")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_schema_param_types(self, client):
        """schema 中参数类型推断正确。"""
        resp = await client.get("/api/strategies/big_bullish/schema")
        data = resp.json()
        param_map = {p["name"]: p for p in data["params"]}
        assert param_map["up_pct_threshold"]["type"] == "float"
        assert param_map["vol_lookback_n"]["type"] == "int"
        assert param_map["require_bullish_close"]["type"] == "bool"

    @pytest.mark.asyncio
    async def test_update_enabled(self, client):
        """PUT /api/strategies/bbi_kdj 更新 enabled。"""
        resp = await client.put(
            "/api/strategies/bbi_kdj",
            json={"enabled": False},
        )
        assert resp.status_code == 200
        assert resp.json()["enabled"] is False

    @pytest.mark.asyncio
    async def test_update_params(self, client):
        """PUT /api/strategies/bbi_kdj 更新参数。"""
        resp = await client.put(
            "/api/strategies/bbi_kdj",
            json={"params": {"j_threshold": 50}},
        )
        assert resp.status_code == 200
        assert resp.json()["params"]["j_threshold"] == 50

    @pytest.mark.asyncio
    async def test_update_nonexistent_404(self, client):
        """PUT /api/strategies/xxx 返回 404。"""
        resp = await client.put(
            "/api/strategies/xxx",
            json={"enabled": True},
        )
        assert resp.status_code == 404
