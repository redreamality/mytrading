# ABOUTME: FastAPI 应用入口，提供应用工厂、GZip 压缩、请求日志中间件、全局错误处理和静态文件服务。
"""FastAPI application entry point.

Features covered:
- Feature 1: FastAPI service starts on 127.0.0.1:18066
- Feature 7: Static file serving in production mode
- Feature 8: GZipMiddleware for response compression
- Feature 9: Request logging middleware (path, method, duration, status)
- Feature 105: 统一 API 错误响应格式
- Feature 106: HTTP 状态码映射
"""
from __future__ import annotations

import logging
import socket
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from web.backend.exceptions import AppError

logger = logging.getLogger("mytrading.web")


# ------------------------------------------------------------------
# Feature 4: Port availability check
# ------------------------------------------------------------------

def check_port_available(host: str, port: int) -> bool:
    """Check if a TCP port is available for binding.

    Returns True if the port is free, False if occupied.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


# ------------------------------------------------------------------
# Feature 9: Request logging middleware
# ------------------------------------------------------------------

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log every HTTP request: method, path, status code, duration."""

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s %d %.1fms",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response


# ------------------------------------------------------------------
# Application factory
# ------------------------------------------------------------------

def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns a fully configured FastAPI instance with:
    - GZipMiddleware (Feature 8)
    - Request logging middleware (Feature 9)
    - Health check endpoint (Feature 1)
    - Static file serving when frontend dist/ exists (Feature 7)
    """
    app = FastAPI(
        title="mytrading Web",
        description="A股量化交易研究工具 Web 界面",
        version="0.1.0",
    )

    # Feature 8: GZip compression
    app.add_middleware(GZipMiddleware, minimum_size=500)

    # Feature 9: Request logging
    app.add_middleware(RequestLoggingMiddleware)

    # ----------------------------------------------------------
    # Feature 105/106: 全局异常处理器
    # ----------------------------------------------------------
    _register_error_handlers(app)

    # ----------------------------------------------------------
    # API routes
    # ----------------------------------------------------------

    @app.get("/api/health")
    async def health_check():
        return {"status": "ok"}

    # Feature 10: Dashboard API
    from web.backend.routers.dashboard import router as dashboard_router
    app.include_router(dashboard_router)

    # Feature 20-27: Selection API
    from web.backend.routers.selection import router as selection_router
    app.include_router(selection_router)

    # Feature 31: Data sync status API
    from web.backend.routers.data import router as data_router
    app.include_router(data_router)

    # Feature 39: K 线 API
    from web.backend.routers.kline import router as kline_router
    app.include_router(kline_router)

    # Feature 74: 策略配置 API
    from web.backend.routers.strategy import router as strategy_router
    app.include_router(strategy_router)

    # Feature 49/50/52/55: 回测 API
    from web.backend.routers.backtest import router as backtest_router
    app.include_router(backtest_router)

    # Feature 116-118: Portfolio API
    from web.backend.routers.portfolio import router as portfolio_router
    app.include_router(portfolio_router)

    # ----------------------------------------------------------
    # Feature 7: Static file serving (production mode)
    # ----------------------------------------------------------
    _mount_static_files(app)

    # Feature 1 Step 4: 确保根路径 / 在无前端产物时也返回 200
    _register_root_fallback(app)

    return app


def _register_error_handlers(app: FastAPI) -> None:
    """注册全局异常处理器。

    Feature #105: 统一 API 错误响应格式 {code, message, detail}
    Feature #106: HTTP 状态码映射
    """

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "detail": exc.detail},
        )

    @app.exception_handler(FileNotFoundError)
    async def file_not_found_handler(request: Request, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"code": "NOT_FOUND", "message": "数据文件未找到", "detail": str(exc)},
        )

    @app.exception_handler(KeyError)
    async def key_error_handler(request: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"code": "VALIDATION_ERROR", "message": f"策略不存在: {exc}", "detail": str(exc)},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"code": "VALIDATION_ERROR", "message": "参数校验失败", "detail": str(exc)},
        )

    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(request: Request, exc: RuntimeError) -> JSONResponse:
        logger.exception("Runtime error")
        return JSONResponse(
            status_code=500,
            content={"code": "RUNTIME_ERROR", "message": "运行时错误", "detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"code": "INTERNAL_ERROR", "message": "服务器内部错误", "detail": None},
        )


def _register_root_fallback(app: FastAPI) -> None:
    """注册根路径 fallback。

    当前端 dist/ 不存在时（即 SPA fallback 未挂载），
    确保根路径 / 返回 200 状态码和一个简单的欢迎页面。
    """
    # 检查是否已有根路径路由（SPA fallback 已注册）
    existing_paths = {route.path for route in app.routes if hasattr(route, "path")}
    if "/{full_path:path}" in existing_paths:
        # SPA fallback 已挂载，无需额外注册
        return

    from fastapi.responses import HTMLResponse

    @app.get("/")
    async def root_fallback() -> HTMLResponse:
        html = (
            "<!DOCTYPE html>\n"
            '<html lang="zh-CN">\n'
            "<head><meta charset=\"utf-8\"><title>mytrading Web</title></head>\n"
            "<body>\n"
            "<h1>mytrading Web</h1>\n"
            "<p>API 服务运行中。前端界面尚未构建。</p>\n"
            "<p>请先执行 <code>cd web/frontend && pnpm install && pnpm build</code>"
            " 构建前端。</p>\n"
            '<p><a href="/api/health">健康检查</a></p>\n'
            "</body>\n"
            "</html>"
        )
        return HTMLResponse(content=html)


def _mount_static_files(app: FastAPI) -> None:
    """Mount frontend static files if the dist/ directory exists.

    In production mode, the frontend is pre-built into web/frontend/dist/.
    FastAPI serves these files as static assets and provides SPA fallback.
    """
    dist_dir = Path(__file__).parent.parent / "frontend" / "dist"
    if not dist_dir.is_dir():
        return

    from starlette.staticfiles import StaticFiles

    # Serve static assets (JS, CSS, images)
    app.mount("/assets", StaticFiles(directory=dist_dir / "assets"), name="assets")

    # SPA fallback: serve index.html for all non-API routes
    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        from starlette.responses import FileResponse

        index_file = dist_dir / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file), media_type="text/html")
        return JSONResponse(
            content={"detail": "Frontend not built"},
            status_code=404,
        )
