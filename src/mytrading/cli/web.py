# ABOUTME: Web 服务启动逻辑（端口检测、uvicorn 启动、浏览器打开）
"""Web 服务器启动子命令。"""
from __future__ import annotations

import argparse
import sys
import webbrowser


def add_web_args(sub: argparse._SubParsersAction) -> None:
    """向子命令解析器注册 web 子命令参数。"""
    web = sub.add_parser("web", help="Start the Web UI server.")
    web.add_argument("--port", type=int, default=18066, help="Port to listen on (default: 18066).")
    web.add_argument("--no-open", action="store_true", help="Do not auto-open browser.")


def run_web_server(args: argparse.Namespace) -> int:
    """启动 FastAPI Web 服务器。

    实现以下功能：
    - Feature #1: 启动信息输出（地址、关闭方式）
    - Feature #3/#126: 默认自动打开浏览器（--no-open 可禁用）
    - Feature #4: 端口占用检测并提示
    - Feature #5: Ctrl+C 优雅关闭（由 uvicorn 处理 SIGINT）
    - Feature #139: 仅监听 127.0.0.1（安全限制）

    Args:
        args: 包含 port 和 no_open 选项的命令行参数。

    Returns:
        退出码，0 表示正常退出，1 表示端口被占用。
    """
    from web.backend.main import check_port_available, create_app

    host = "127.0.0.1"
    port = int(args.port)

    # Feature 4: Check port availability
    if not check_port_available(host, port):
        print(f"端口 {port} 已被占用，请使用 --port 指定其他端口", file=sys.stderr)
        return 1

    app = create_app()

    # Feature 1: Print startup info
    url = f"http://{host}:{port}"
    print(f"mytrading Web 服务启动中...")
    print(f"  访问地址: {url}")
    print(f"  关闭方式: Ctrl+C")

    # Feature 3: Auto-open browser (unless --no-open)
    if not args.no_open:
        webbrowser.open(url)

    # Feature 5: Graceful shutdown via Ctrl+C (uvicorn handles SIGINT)
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")
    return 0
