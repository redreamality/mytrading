"""策略配置 API 单元测试。

Feature #74: GET /api/strategies 返回所有策略配置。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import httpx
from httpx import ASGITransport

from web.backend.main import create_app


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def client(app):
    transport = ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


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
