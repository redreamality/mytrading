// ABOUTME: 回测模块的 TypeScript 类型定义，包括策略配置、回测请求/响应、SSE 状态事件等接口。

/** 策略配置项（对应后端 GET /api/strategies 返回的单个策略）。 */
export interface StrategyConfigItem {
  /** 策略唯一标识名称，如 "bbi_kdj" */
  name: string
  /** 策略描述，如 "少妇战法：BBI导数上升 + KDJ超卖 + DIF>0" */
  description: string
  /** 是否启用 */
  enabled: boolean
  /** 策略参数键值对 */
  params: Record<string, any>
}

/** POST /api/backtest/run 请求体。 */
export interface BacktestRunRequest {
  /** 策略名称 */
  strategy: string
  /** 回测开始日期 (YYYY-MM-DD) */
  start_date: string
  /** 回测结束日期 (YYYY-MM-DD) */
  end_date: string
  /** 初始资金（默认 100000） */
  initial_capital: number
  /** 最大持仓数（默认 5） */
  max_positions: number
  /** 单只股票仓位比例 0~1（默认 0.2） */
  position_size: number
  /** 默认持仓天数（默认 5） */
  holding_days: number
  /** 止损比例，null 表示不设置 */
  stop_loss: number | null
  /** 止盈比例，null 表示不设置 */
  take_profit: number | null
  /** 策略参数覆盖，null 表示使用默认参数 */
  strategy_params: Record<string, any> | null
}

/** POST /api/backtest/run 响应。 */
export interface BacktestTaskResponse {
  /** 回测任务 UUID */
  task_id: string
  /** 任务状态：pending / running / completed / failed */
  status: string
}

/** SSE GET /api/backtest/status/{task_id} 推送的状态事件。 */
export interface BacktestStatusEvent {
  /** 任务当前状态 */
  status: 'pending' | 'running' | 'completed' | 'failed'
  /** 已运行秒数 */
  elapsed_seconds: number
  /** 当前阶段描述，如 "正在初始化回测引擎..." */
  progress: string | null
  /** 回测完成时的结果数据 */
  result: any | null
  /** 回测失败时的错误信息 */
  error: string | null
  /** Feature #53: 结果文件 ID，completed 时有值 */
  result_id: string | null
}

/** Feature #76: 单个策略参数的 schema 定义。 */
export interface StrategyParamSchema {
  name: string
  type: 'float' | 'int' | 'bool'
  default: any
  description: string
  min?: number
  max?: number
  step?: number
}

/** Feature #76: GET /api/strategies/{name}/schema 响应。 */
export interface StrategySchemaResponse {
  name: string
  description: string
  params: StrategyParamSchema[]
}

/** Feature #56-61: 回测历史记录摘要。 */
export interface BacktestHistoryItem {
  /** 结果文件 ID（不含 .json 后缀） */
  result_id: string
  /** 策略名称 */
  strategy: string
  /** 回测开始日期 */
  start_date: string
  /** 回测结束日期 */
  end_date: string
  /** 总收益率（损坏文件为 null） */
  total_return: number | null
  /** 最大回撤（损坏文件为 null） */
  max_drawdown: number | null
  /** 生成时间 ISO 格式 */
  generated_at: string
  /** JSON 解析失败时为 true (#61) */
  is_corrupted: boolean
}

/** Feature #56: GET /api/backtest/history 响应。 */
export interface BacktestHistoryResponse {
  records: BacktestHistoryItem[]
  total: number
}

/** Feature #62: 单笔交易记录。 */
export interface BacktestTradeItem {
  /** 股票代码 */
  code: string
  /** 买入日期 */
  buy_date: string
  /** 买入价格 */
  buy_price: number
  /** 卖出日期 */
  sell_date: string
  /** 卖出价格 */
  sell_price: number
  /** 交易股数 */
  shares: number
  /** 收益率 */
  return: number
  /** 持仓天数 */
  holding_days: number
  /** 退出原因 */
  exit_reason: string
  /** 策略名称 */
  strategy_name: string
}

/** Feature #62: 完整的 11 个绩效指标。 */
export interface BacktestMetricsDetail {
  /** 总收益率 */
  total_return: number
  /** 年化收益率 */
  annualized_return: number
  /** 胜率 */
  win_rate: number
  /** 最大回撤 */
  max_drawdown: number
  /** 夏普比率 */
  sharpe_ratio: number
  /** 总交易次数 */
  total_trades: number
  /** 盈利交易数 */
  winning_trades: number
  /** 亏损交易数 */
  losing_trades: number
  /** 平均每笔收益率 */
  avg_return_per_trade: number
  /** 平均持仓天数 */
  avg_holding_days: number
  /** 盈亏比 */
  profit_factor: number
}

/** Feature #62: GET /api/backtest/{result_id}/result 响应。 */
export interface BacktestResultDetail {
  /** 结果文件 ID（不含 .json 后缀） */
  result_id: string
  /** 策略名称 */
  strategy: string
  /** 回测开始日期 */
  start_date: string
  /** 回测结束日期 */
  end_date: string
  /** 生成时间 ISO 格式 */
  generated_at: string
  /** 完整的 11 个绩效指标 */
  metrics: BacktestMetricsDetail
  /** 交易明细列表 */
  trades: BacktestTradeItem[]
  /** 权益曲线数据 [[date, value], ...] */
  equity_curve: [string, number][]
  /** 回测参数（初始资金、持仓数等） */
  params: Record<string, any>
  /** Feature #113: 兼容旧格式日期 */
  period?: { start: string; end: string }
}
