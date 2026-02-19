// ABOUTME: 回测对比模块的 TypeScript 类型定义，包括对比请求/响应和单条对比数据接口。
// Feature #69-73: 回测对比相关类型。

/** Feature #69: 对比中的单个回测结果。 */
export interface BacktestCompareItem {
  /** 结果文件 ID */
  result_id: string
  /** 策略名称 */
  strategy: string
  /** 回测开始日期 */
  start_date: string
  /** 回测结束日期 */
  end_date: string
  /** 绩效指标键值对 */
  metrics: Record<string, number>
  /** 权益曲线数据 [[date, value], ...] */
  equity_curve: [string, number][]
  /** 回测参数（可选） */
  params: Record<string, any> | null
}

/** Feature #69: POST /api/backtest/compare 响应。 */
export interface BacktestCompareResponse {
  /** 各回测结果对比数据列表 */
  items: BacktestCompareItem[]
  /** 指标名称列表（用于前端生成表头） */
  metric_keys: string[]
}
