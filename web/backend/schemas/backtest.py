"""回测 API 请求/响应模型。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BacktestRunRequest(BaseModel):
    """POST /api/backtest/run 请求体。

    Attributes:
        strategy: 策略名称（需与 configs/strategies.json 中的 key 一致）
        start_date: 回测开始日期 (YYYY-MM-DD)
        end_date: 回测结束日期 (YYYY-MM-DD)
        initial_capital: 初始资金（必须 > 0，默认 100000）
        max_positions: 最大持仓数（必须 >= 1，默认 5）
        position_size: 单只股票仓位比例（0 < x <= 1，默认 0.2）
        holding_days: 默认持仓天数（必须 >= 1，默认 5）
        stop_loss: 止损比例，None 表示不设置
        take_profit: 止盈比例，None 表示不设置
        strategy_params: 策略参数覆盖，None 表示使用默认参数
    """

    strategy: str
    start_date: str
    end_date: str
    initial_capital: float = Field(default=100000.0, gt=0, description="初始资金")
    max_positions: int = Field(default=5, ge=1, description="最大持仓数")
    position_size: float = Field(default=0.2, gt=0, le=1, description="单只股票仓位比例")
    holding_days: int = Field(default=5, ge=1, description="默认持仓天数")
    stop_loss: float | None = Field(default=None, description="止损比例")
    take_profit: float | None = Field(default=None, description="止盈比例")
    strategy_params: dict[str, Any] | None = Field(default=None, description="策略参数覆盖")


class BacktestTaskResponse(BaseModel):
    """POST /api/backtest/run 响应。

    Attributes:
        task_id: 回测任务的 UUID v4 标识
        status: 任务初始状态，固定为 "pending"
    """

    task_id: str
    status: str  # "pending" | "running" | "completed" | "failed"


class BacktestStatusEvent(BaseModel):
    """SSE 推送的回测状态事件。

    通过 GET /api/backtest/status/{task_id} 的 SSE 流推送。

    Attributes:
        status: 任务当前状态 (running / completed / failed)
        elapsed_seconds: 任务已运行的秒数
        progress: 当前阶段描述，如 "正在初始化回测引擎..."
        result: 回测完成时的结果数据字典，未完成时为 None
        error: 回测失败时的错误信息，未失败时为 None
        result_id: 结果文件 ID (Feature #53)，completed 时有值，格式为 {strategy}_{start}_{end}
    """

    status: str  # "running" | "completed" | "failed"
    elapsed_seconds: float = 0.0
    progress: str | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    result_id: str | None = None  # 结果文件 ID，completed 时有值


class BacktestHistoryItem(BaseModel):
    """历史回测记录摘要。

    Feature #56-61: 回测历史列表中的单条记录。

    Attributes:
        result_id: 结果文件 ID（不含 .json 后缀）
        strategy: 策略名称
        start_date: 回测开始日期
        end_date: 回测结束日期
        total_return: 总收益率（损坏文件为 None）
        max_drawdown: 最大回撤（损坏文件为 None）
        generated_at: 生成时间 ISO 格式
        is_corrupted: JSON 解析失败时为 True (#61)
    """

    result_id: str
    strategy: str = ""
    start_date: str = ""
    end_date: str = ""
    total_return: float | None = None
    max_drawdown: float | None = None
    generated_at: str = ""
    is_corrupted: bool = False


class BacktestHistoryResponse(BaseModel):
    """GET /api/backtest/history 响应。

    Feature #56: 回测历史记录列表。
    """

    records: list[BacktestHistoryItem]
    total: int
