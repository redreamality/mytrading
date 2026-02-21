// ABOUTME: Portfolio 持仓管理模块的 TypeScript 类型定义，包含持仓、交易记录和分析聚合的数据结构。
// Feature #116-#118: 持仓 CRUD、交易记录、持仓分析聚合

/** 持仓记录（含计算字段：成本、市值、浮动盈亏等）。 */
export interface HoldingRecord {
  code: string
  name: string
  buy_date: string
  buy_price: number
  shares: number
  current_price: number
  strategy_name: string
  industry: string
  created_at: string
  cost_basis: number
  market_value: number
  unrealized_pnl: number
  unrealized_pnl_pct: number
  position_ratio: number
}

/** 已平仓交易记录（含盈亏计算结果）。 */
export interface ClosedTradeRecord {
  code: string
  name: string
  buy_date: string
  sell_date: string
  buy_price: number
  sell_price: number
  shares: number
  return_pct: number
  holding_days: number
  exit_reason: string
  strategy_name: string
  gross_pnl: number
  net_pnl: number
}

/** 组合汇总统计（总资产、总盈亏、可用资金等）。 */
export interface PortfolioSummary {
  total_assets: number
  total_market_value: number
  available_cash: number
  total_pnl: number
  total_pnl_pct: number
  position_count: number
  total_position_ratio: number
}

/** 分布数据项（用于饼图：仓位分布、行业分布）。 */
export interface DistributionItem {
  name: string
  value: number
}

/** 月度收益数据（用于热力图）。 */
export interface MonthlyReturn {
  month: string
  return_pct: number
}

/** 持仓分析聚合响应（汇总 + 分布 + 曲线 + 月度收益）。 */
export interface PortfolioAnalysis {
  summary: PortfolioSummary
  holdings: HoldingRecord[]
  position_distribution: DistributionItem[]
  industry_distribution: DistributionItem[]
  equity_curve: [string, number][]
  drawdown_curve: [string, number][]
  monthly_returns: MonthlyReturn[]
}

/** 持仓模式：实盘 live / 模拟 sim。 */
export type PortfolioMode = 'live' | 'sim'

/** 创建持仓请求参数。 */
export interface HoldingCreate {
  code: string
  name?: string
  buy_date: string
  buy_price: number
  shares: number
  strategy_name?: string
  industry?: string
}

/** 更新持仓请求参数。 */
export interface HoldingUpdate {
  current_price?: number
  name?: string
  industry?: string
}

/** 买入请求参数。 */
export interface BuyRequest {
  code: string
  name?: string
  buy_date: string
  buy_price: number
  shares: number
  strategy_name?: string
  industry?: string
}

/** 卖出请求参数。 */
export interface SellRequest {
  code: string
  sell_date: string
  sell_price: number
  shares: number
  exit_reason?: string
}
