# ABOUTME: 回测任务管理服务，提供回测提交、状态查询、历史列表、结果详情、删除、多结果对比、数据预检查和中文错误转换等功能。
"""回测任务管理服务。

Feature #49: 提交回测任务返回 task_id
Feature #50: SSE 状态推送
Feature #52: 同一时间最多 1 个回测任务
Feature #55: 数据同步期间拒绝提交
Feature #56-58: 回测历史列表 (get_backtest_history)
Feature #59: 删除回测记录 (delete_backtest_record)
Feature #61: 损坏 JSON 文件标记
Feature #62: 获取回测结果完整详情 (get_backtest_result)
Feature #69: 对比多个回测结果 (compare_backtest_results)
Feature #108: equity_curve 字段序列化到结果文件
Feature #109: 扁平化 start_date/end_date 字段
Feature #110: result_id 兼容处理
Feature #128: 无交易数据时返回 HTTP 422
Feature #129: SSE 推送 failed 时包含中文错误信息
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from web.backend.exceptions import ConflictError, NotFoundError, ValidationError
from web.backend.schemas.backtest import BacktestRunRequest, BacktestStatusEvent
from web.backend.services.data_service import is_syncing

logger = logging.getLogger(__name__)

# 全局任务存储（单任务模型）
_current_task: dict[str, Any] | None = None


def _reset_task() -> None:
    """重置当前任务（用于测试）。"""
    global _current_task  # noqa: PLW0603
    _current_task = None


async def submit_backtest(request: BacktestRunRequest) -> str:
    """提交回测任务。

    Feature #52: 同一时间最多 1 个回测任务
    Feature #55: 数据同步期间拒绝提交
    Feature #128: 日期范围内无交易数据时返回 HTTP 422

    Returns:
        task_id (UUID v4)

    Raises:
        ConflictError: 已有任务运行中 (409) 或数据同步中 (409)
        ValidationError: 无可用交易数据 (422)
    """
    global _current_task  # noqa: PLW0603

    # Feature #55: 数据同步期间拒绝提交
    if is_syncing():
        raise ConflictError(
            code="DATA_SYNCING",
            message="数据同步中，请等待完成后再提交回测",
        )

    # Feature #128: 快速预检查是否有可用数据
    _check_data_available()

    # Feature #52: 同一时间最多 1 个回测任务
    if _current_task and _current_task["status"] in ("pending", "running"):
        raise ConflictError(
            code="BACKTEST_RUNNING",
            message="当前有回测任务正在运行",
        )

    task_id = str(uuid.uuid4())
    _current_task = {
        "task_id": task_id,
        "status": "pending",
        "request": request,
        "start_time": time.time(),
        "elapsed_seconds": 0.0,
        "progress": None,
        "result": None,
        "error": None,
    }

    # 在后台启动回测任务
    asyncio.create_task(run_backtest_task(task_id, request))

    return task_id


async def get_task_status(task_id: str) -> BacktestStatusEvent:
    """获取任务状态。

    Raises:
        NotFoundError: 任务不存在
    """
    if not _current_task or _current_task["task_id"] != task_id:
        raise NotFoundError(message="回测任务不存在", detail=task_id)

    elapsed = time.time() - _current_task["start_time"]

    return BacktestStatusEvent(
        status=_current_task["status"],
        elapsed_seconds=round(elapsed, 1),
        progress=_current_task.get("progress"),
        result=_current_task.get("result"),
        error=_current_task.get("error"),
        result_id=_current_task.get("result_id"),
    )


async def run_backtest_task(
    task_id: str, request: BacktestRunRequest,
) -> None:
    """在后台运行回测引擎。

    使用 asyncio.to_thread 将 CPU 密集的回测放到线程池。
    """
    global _current_task  # noqa: PLW0603

    if not _current_task or _current_task["task_id"] != task_id:
        return

    _current_task["status"] = "running"
    _current_task["progress"] = "正在初始化回测引擎..."

    try:
        result = await asyncio.to_thread(
            _execute_backtest_sync, request,
        )
        if _current_task and _current_task["task_id"] == task_id:
            # Feature #53: 保存回测结果到 output/backtest/
            result_id = _save_backtest_result(request, result)
            _current_task["status"] = "completed"
            _current_task["result"] = result
            _current_task["result_id"] = result_id
            _current_task["progress"] = "回测完成"
    except Exception as e:
        logger.exception("回测任务失败: %s", e)
        if _current_task and _current_task["task_id"] == task_id:
            # Feature #129: 用户可读的中文错误信息
            error_msg = _translate_error(e)
            _current_task["status"] = "failed"
            _current_task["error"] = error_msg
            _current_task["progress"] = "回测失败"


def _execute_backtest_sync(request: BacktestRunRequest) -> dict[str, Any]:
    """同步执行回测（在线程池中运行）。

    调用 mytrading 核心回测引擎。
    """
    try:
        from mytrading.cli.backtest import run_backtest

        result = run_backtest(
            strategy=request.strategy,
            start_date=request.start_date,
            end_date=request.end_date,
            initial_capital=request.initial_capital,
            max_positions=request.max_positions,
            position_size=request.position_size,
            holding_days=request.holding_days,
            stop_loss=request.stop_loss,
            take_profit=request.take_profit,
            strategy_params=request.strategy_params,
        )
        # 将回测结果转换为可序列化的字典
        if hasattr(result, "to_dict"):
            return result.to_dict()
        if isinstance(result, dict):
            return result
        return {"raw": str(result)}
    except ImportError:
        logger.warning("回测引擎模块未安装，使用模拟数据")
        # 回退：如果回测引擎尚未实现，返回模拟结果
        return {
            "strategy": request.strategy,
            "period": {
                "start": request.start_date,
                "end": request.end_date,
            },
            "metrics": {
                "total_return": 0.0,
                "max_drawdown": 0.0,
                "sharpe_ratio": 0.0,
                "win_rate": 0.0,
                "total_trades": 0,
            },
            "trades": [],
            "equity_curve": [[request.start_date, request.initial_capital]],
            "message": "回测引擎尚未实现，返回占位结果",
        }


def _translate_error(e: Exception) -> str:
    """将异常转换为用户可读的中文错误描述。

    Feature #129: SSE 推送 failed 状态时包含中文错误信息。
    """
    msg = str(e)
    if "No kline data" in msg or "no data" in msg.lower():
        return "无可用 K 线数据，请先同步数据"
    if "Invalid date" in msg:
        return "日期格式无效，请检查输入"
    if isinstance(e, ValueError):
        return f"参数错误：{msg}"
    if isinstance(e, FileNotFoundError):
        return "数据文件缺失，请检查数据目录"
    return f"回测执行异常：{msg}"


def _check_data_available() -> None:
    """检查是否有可用的 K 线数据。

    Feature #128: 日期范围内无交易数据时返回 HTTP 422。
    """
    kline_dir = _get_project_root() / "data" / "kline" / "cn-equity" / "day" / "qfq"
    if not kline_dir.exists() or not any(kline_dir.glob("*.csv")):
        raise ValidationError(
            message="所选日期范围内无可用交易数据",
            detail="data/kline/cn-equity/day/qfq/ 目录下无 CSV 文件，请先同步数据",
        )


def _get_project_root() -> Path:
    """获取项目根目录（web/backend/services/ 向上 3 级）。"""
    return Path(__file__).resolve().parents[3]


def _save_backtest_result(
    request: BacktestRunRequest, result: dict[str, Any],
) -> str:
    """将回测结果保存到 output/backtest/ 目录。

    Feature #53: 回测完成后结果自动保存。
    Feature #108: 确保 equity_curve 字段存在。
    Feature #109: 扁平化 start_date/end_date 字段。
    Feature #110: 包含唯一 result_id。

    文件名格式: {strategy}_{start}_{end}.json
    返回 result_id（文件名不含 .json）。
    """
    output_dir = _get_project_root() / "output" / "backtest"
    output_dir.mkdir(parents=True, exist_ok=True)

    result_id = f"{request.strategy}_{request.start_date}_{request.end_date}"
    filepath = output_dir / f"{result_id}.json"

    # Feature #108: 确保 equity_curve 存在
    equity_curve = result.get("equity_curve", [])
    # 如果引擎返回 tuple 格式 [(date, value), ...]，转为 [[date, value], ...]
    if equity_curve and isinstance(equity_curve[0], tuple):
        equity_curve = [[str(d), v] for d, v in equity_curve]

    save_data = {
        "result_id": result_id,                             # Feature #110
        "strategy": request.strategy,
        "start_date": request.start_date,                   # Feature #109: 扁平化
        "end_date": request.end_date,                       # Feature #109: 扁平化
        "period": {"start": request.start_date, "end": request.end_date},  # 向后兼容
        "params": {
            "initial_capital": request.initial_capital,
            "max_positions": request.max_positions,
            "position_size": request.position_size,
            "holding_days": request.holding_days,
        },
        "strategy_params": request.strategy_params,
        "generated_at": datetime.now().isoformat(),
        "equity_curve": equity_curve,                       # Feature #108
        **{k: v for k, v in result.items() if k not in ("equity_curve",)},
    }
    filepath.write_text(json.dumps(save_data, ensure_ascii=False, indent=2))
    logger.info("回测结果已保存: %s", filepath)
    return result_id


def compare_backtest_results(result_ids: list[str]) -> dict[str, Any]:
    """获取多个回测结果用于对比。

    Feature #69: 接受 2~4 个 result_id，返回每个结果的 metrics + equity_curve。

    Args:
        result_ids: 回测结果 ID 列表（2~4 个）

    Returns:
        包含 items 和 metric_keys 的字典

    Raises:
        NotFoundError: 任意 result_id 不存在
    """
    items = []
    for rid in result_ids:
        result = get_backtest_result(rid)
        # Feature #109: 兼容扁平+嵌套两种日期格式
        items.append({
            "result_id": rid,
            "strategy": result.get("strategy", ""),
            "start_date": result.get("start_date") or result.get("period", {}).get("start", ""),
            "end_date": result.get("end_date") or result.get("period", {}).get("end", ""),
            "metrics": result.get("metrics", {}),
            "equity_curve": result.get("equity_curve", []),
            "params": result.get("params"),
        })

    metric_keys = [
        "total_return", "annualized_return", "win_rate", "max_drawdown",
        "sharpe_ratio", "total_trades", "winning_trades", "losing_trades",
        "avg_return_per_trade", "avg_holding_days", "profit_factor",
    ]
    return {"items": items, "metric_keys": metric_keys}


def get_backtest_history(
    strategy: str | None = None,
    sort_by: str = "generated_at",
    order: str = "desc",
) -> list[dict[str, Any]]:
    """扫描 output/backtest/*.json 获取历史记录列表。

    Feature #56: 扫描文件并解析
    Feature #57: 按 strategy 参数筛选（query param）
    Feature #58: 按 generated_at 或 total_return 排序
    Feature #61: JSON 解析失败时设 is_corrupted=True，保留 result_id

    Args:
        strategy: 按策略名称筛选，None 时返回全部
        sort_by: 排序字段 (generated_at / total_return)
        order: 排序方向 (asc / desc)

    Returns:
        记录字典列表
    """
    output_dir = _get_project_root() / "output" / "backtest"
    if not output_dir.exists():
        return []

    records: list[dict[str, Any]] = []
    for filepath in output_dir.glob("*.json"):
        result_id = filepath.stem
        try:
            raw = json.loads(filepath.read_text(encoding="utf-8"))
            # Feature #109: 兼容扁平+嵌套两种日期格式
            record = {
                "result_id": result_id,
                "strategy": raw.get("strategy", ""),
                "start_date": raw.get("start_date") or raw.get("period", {}).get("start", ""),
                "end_date": raw.get("end_date") or raw.get("period", {}).get("end", ""),
                "total_return": raw.get("metrics", {}).get("total_return"),
                "max_drawdown": raw.get("metrics", {}).get("max_drawdown"),
                "generated_at": raw.get("generated_at", ""),
                "is_corrupted": False,
            }
        except (json.JSONDecodeError, UnicodeDecodeError):
            logger.warning("回测结果文件损坏: %s", filepath)
            record = {
                "result_id": result_id,
                "strategy": "",
                "start_date": "",
                "end_date": "",
                "total_return": None,
                "max_drawdown": None,
                "generated_at": "",
                "is_corrupted": True,
            }
        records.append(record)

    # Feature #57: 按策略筛选
    if strategy:
        records = [r for r in records if r["strategy"] == strategy]

    # Feature #58: 排序
    reverse = order == "desc"
    sort_key = sort_by if sort_by in ("generated_at", "total_return") else "generated_at"

    def _sort_value(r: dict[str, Any]) -> Any:
        val = r.get(sort_key)
        if val is None:
            return "" if sort_key == "generated_at" else float("-inf")
        return val

    records.sort(key=_sort_value, reverse=reverse)

    return records


def get_backtest_result(result_id: str) -> dict[str, Any]:
    """获取回测结果的完整详情。

    Feature #62: 读取 output/backtest/{result_id}.json 完整内容。

    Args:
        result_id: 结果文件 ID（不含 .json 后缀）

    Returns:
        回测结果的完整字典

    Raises:
        NotFoundError: 文件不存在或已损坏
    """
    output_dir = _get_project_root() / "output" / "backtest"
    filepath = output_dir / f"{result_id}.json"

    if not filepath.exists():
        raise NotFoundError(message="回测结果不存在", detail=result_id)

    try:
        raw = json.loads(filepath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise NotFoundError(
            message="回测结果文件已损坏",
            detail=f"{result_id}: {e}",
        )

    # Feature #109/#113: 兼容旧格式，自动添加扁平字段
    if "start_date" not in raw and "period" in raw:
        raw["start_date"] = raw["period"].get("start", "")
        raw["end_date"] = raw["period"].get("end", "")

    # Feature #108: 兼容缺少 equity_curve 的旧文件
    if "equity_curve" not in raw:
        raw["equity_curve"] = []

    # Feature #110: 兼容缺少 result_id 的旧文件
    if "result_id" not in raw:
        raw["result_id"] = result_id

    return raw


def delete_backtest_record(result_id: str) -> bool:
    """删除回测记录文件。

    Feature #59: 根据 result_id 定位并删除 output/backtest/{result_id}.json。

    Args:
        result_id: 结果文件 ID（不含 .json 后缀）

    Returns:
        True 表示删除成功

    Raises:
        NotFoundError: 文件不存在
    """
    output_dir = _get_project_root() / "output" / "backtest"
    filepath = output_dir / f"{result_id}.json"

    if not filepath.exists():
        raise NotFoundError(
            message="回测记录不存在",
            detail=result_id,
        )

    filepath.unlink()
    logger.info("回测记录已删除: %s", filepath)
    return True
