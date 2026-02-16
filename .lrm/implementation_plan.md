# 实施计划：Feature #1 — CLI 命令 mytrading web 启动 FastAPI 服务

## 1. 功能概述

| 字段 | 值 |
|------|-----|
| Feature ID | #1 |
| PRD ID | FR-01 |
| 模块 | web-server |
| 描述 | CLI 命令 mytrading web 启动 FastAPI 服务 |
| 依赖 | 无 |
| 被依赖 | #2, #3, #4, #5, #6, #7, #8, #9, #10, #11, #12, #13, #20, #24（几乎所有后续功能） |

## 2. 验收步骤（来自 feature_list.json）

1. ✅ Step 1: 在终端执行 `mytrading web`
2. ✅ Step 2: 验证终端输出包含访问地址 `http://127.0.0.1:18066`
3. ✅ Step 3: 验证终端输出包含关闭方式提示 `Ctrl+C`
4. ⚠️ Step 4: 验证 FastAPI 服务启动成功，`http://127.0.0.1:18066` 返回 200

## 3. 现有代码分析

### 3.1 已实现部分（commit 7a6c8e6）

| 文件 | 状态 | 说明 |
|------|------|------|
| `web/__init__.py` | ✅ 已存在 | 空 init |
| `web/backend/__init__.py` | ✅ 已存在 | 空 init |
| `web/backend/main.py` (131行) | ✅ 已实现 | FastAPI app 工厂、GZip、日志中间件、health 端点、静态文件挂载 |
| `src/mytrading/cli_main.py` | ✅ 已实现 | `web` 子命令解析 + `_run_web_server()` 函数 |
| `web/backend/tests/test_main.py` (109行) | ✅ 已存在 | 健康检查、GZip、日志、静态文件测试 |
| `web/backend/tests/test_cli_web.py` (72行) | ✅ 已存在 | CLI 参数解析、端口检测测试 |

### 3.2 缺失/需修复部分

**核心问题：Feature #1 的 Step 4 要求 `http://127.0.0.1:18066` 返回 200**

当前情况：
- `/api/health` 端点返回 200 ✅
- 根路径 `/` 没有注册任何路由，在无 frontend/dist 时返回 404 ❌
- `_mount_static_files()` 仅在 `web/frontend/dist/` 存在时才挂载 SPA fallback
- **`web/frontend/` 目录完全不存在** — 没有前端代码

**这意味着：**
1. 需要确保根路径 `/` 在没有前端构建产物时也能返回 200
2. 需要一个可运行的 e2e 测试来验证整个启动流程（进程启动 → HTTP 可访问 → 正常退出）

### 3.3 SPA Fallback 问题

当前 `spa_fallback` 函数返回的是 `JSONResponse({"detail": "SPA served"})`，并非真正的 index.html 文件内容。这在后续 Feature #7 中会是问题，但不影响 Feature #1。

## 4. 实现方案

### 4.1 需要修改的文件

| 文件 | 操作 | 说明 |
|------|------|------|
| `web/backend/main.py` | **修改** | 添加根路径 `/` 的 fallback 响应，当无前端产物时返回简单欢迎页 HTML |
| `web/backend/tests/test_main.py` | **修改** | 添加根路径 200 测试 |
| `web/backend/tests/test_e2e_server.py` | **新建** | 进程级 e2e 测试：启动服务 → HTTP 请求 → 验证输出 → 关闭 |

### 4.2 具体实现

#### 4.2.1 修改 `web/backend/main.py`

在 `create_app()` 中，`_mount_static_files(app)` 之后添加根路径 fallback：

```python
# 在 _mount_static_files(app) 之后
# 如果没有前端 dist，注册一个简单的根路径 fallback
_register_root_fallback(app)
```

新增函数 `_register_root_fallback(app)`：

```python
def _register_root_fallback(app: FastAPI) -> None:
    """注册根路径 fallback。

    当前端 dist/ 不存在时（即 SPA fallback 未挂载），
    确保根路径 / 返回 200 状态码和一个简单的欢迎页面。
    """
    # 检查是否已有根路径路由（SPA fallback 已注册）
    existing_paths = {route.path for route in app.routes if hasattr(route, 'path')}
    if "/{full_path:path}" in existing_paths:
        # SPA fallback 已挂载，无需额外注册
        return

    from fastapi.responses import HTMLResponse

    @app.get("/")
    async def root_fallback():
        html = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>mytrading Web</title></head>
<body>
<h1>mytrading Web</h1>
<p>API 服务运行中。前端界面尚未构建。</p>
<p>请先执行 <code>cd web/frontend && pnpm install && pnpm build</code> 构建前端。</p>
<p><a href="/api/health">健康检查</a></p>
</body>
</html>"""
        return HTMLResponse(content=html)
```

**要点**：
- 根路径 `/` 返回 200 状态码 + 简单 HTML
- 不干扰已有的 SPA fallback 路由
- 无前端时提供明确指引

#### 4.2.2 修改 `web/backend/tests/test_main.py`

在 `TestHealthEndpoint` 类后添加：

```python
class TestRootFallback:
    """Feature 1 Step 4: Root path returns 200 when no frontend dist."""

    @pytest.mark.asyncio
    async def test_root_returns_200(self, client):
        """根路径应返回 200（无论前端是否构建）"""
        resp = await client.get("/")
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_root_contains_html(self, client):
        """根路径应返回 HTML 内容"""
        resp = await client.get("/")
        assert "text/html" in resp.headers.get("content-type", "")
```

#### 4.2.3 新建 `web/backend/tests/test_e2e_server.py`

```python
"""E2E test: verify `mytrading web` starts, serves HTTP, and can be stopped.

This test spawns a real server process and makes HTTP requests to it.
Covers Feature #1 validation steps 1-4.
"""
from __future__ import annotations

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

    def test_server_starts_and_responds(self):
        """启动 mytrading web，验证 HTTP 200，然后关闭"""
        port = _find_free_port()
        proc = subprocess.Popen(
            [sys.executable, "-m", "mytrading", "web", "--port", str(port), "--no-open"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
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
        )
        try:
            assert _wait_for_server("127.0.0.1", port)

            # 读取 stdout（非阻塞方式难以实现，用 terminate 后读取）
        finally:
            proc.terminate()
            stdout, stderr = proc.communicate(timeout=10)

        # Step 2: 输出包含访问地址
        assert f"http://127.0.0.1:{port}" in stdout
        # Step 3: 输出包含关闭方式
        assert "Ctrl+C" in stdout
```

## 5. TDD 测试策略

### 5.1 先写测试（红）

1. **单元测试** `test_main.py`：
   - `test_root_returns_200` — 验证根路径返回 200
   - `test_root_contains_html` — 验证返回 HTML 内容

2. **E2E 测试** `test_e2e_server.py`：
   - `test_server_starts_and_responds` — 进程启动 → HTTP 200
   - `test_server_stdout_contains_url_and_hint` — 输出格式验证

### 5.2 实现代码（绿）

- 修改 `web/backend/main.py` 添加根路径 fallback

### 5.3 重构（蓝）

- 确保代码简洁，无冗余

### 5.4 测试执行命令

```bash
# 单元测试
uv run pytest web/backend/tests/test_main.py -v

# E2E 测试
uv run pytest web/backend/tests/test_e2e_server.py -v

# 全部 web 后端测试
uv run pytest web/backend/tests/ -v
```

## 6. 编码规范检查清单

- [ ] 使用 `from __future__ import annotations` 在所有新文件顶部
- [ ] 函数签名包含完整的类型注解
- [ ] 文档字符串使用中/英混合风格（与项目一致）
- [ ] 模块顶部有功能说明注释
- [ ] 文件行数合理（单个文件不超过 300 行）
- [ ] 命名规范：snake_case 函数、PascalCase 类、UPPER_SNAKE_CASE 常量
- [ ] 测试文件使用 `pytest.mark.asyncio` 标记异步测试
- [ ] 新增交互细节已有对应 e2e 测试验证行为（CLAUDE.md 要求）

## 7. 回归风险评估

### 7.1 可能受影响的已有功能

| 功能 | 风险 | 说明 |
|------|------|------|
| `/api/health` 端点 | 低 | 新增根路径不影响已有 API 路由 |
| 静态文件挂载 | 低 | `_register_root_fallback` 会检测 SPA fallback 是否已挂载，避免冲突 |
| CLI 参数解析 | 无 | 不修改 `_parse_args()` |
| 现有 12 个后端测试 | 无 | 新增测试，不修改已有测试 |

### 7.2 回归验证测试

```bash
# 完整回归
uv run pytest web/backend/tests/ -v
uv run pytest tests/ -v
```

## 8. 实现步骤顺序

1. **Step 1**: 新建 `web/backend/tests/test_e2e_server.py`（先写 e2e 测试）
2. **Step 2**: 修改 `web/backend/tests/test_main.py`（添加根路径测试）
3. **Step 3**: 运行测试确认失败（红）
4. **Step 4**: 修改 `web/backend/main.py`（添加根路径 fallback + `_register_root_fallback` 函数）
5. **Step 5**: 运行测试确认通过（绿）
6. **Step 6**: 运行全量回归测试

## 9. 附加说明：后续连锁解锁

Feature #1 通过后将解锁以下功能（直接依赖）：
- **#2**: 支持 --port 参数 → 已实现，需验证
- **#3**: 支持 --no-open 参数 → 已实现，需验证
- **#4**: 端口占用检测 → 已实现，需验证
- **#5**: Ctrl+C 优雅关闭 → 已实现，需验证
- **#6**: data 目录不存在时的处理 → 需新增实现
- **#7**: 静态文件服务 → 需前端构建产物
- **#8**: GZip 中间件 → 已实现，需验证
- **#9**: 请求日志中间件 → 已实现，需验证
- **#10**: Dashboard API → 需新增实现
- **#20**: 选股页面策略列表 → 需前端实现
- **#24**: 选股 API → 需新增实现

**建议**：Feature #1 通过后，优先批量验证 #2-#5、#8-#9（代码已存在），然后再实现 #10（Dashboard API）。

## 10. 文件修改汇总

| 文件路径 | 操作 | 预计变更行数 |
|----------|------|------------|
| `web/backend/main.py` | 修改 | +30 行 |
| `web/backend/tests/test_main.py` | 修改 | +15 行 |
| `web/backend/tests/test_e2e_server.py` | 新建 | ~85 行 |
| **总计** | | ~130 行 |
