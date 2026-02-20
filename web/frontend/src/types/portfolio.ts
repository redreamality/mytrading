// ABOUTME: Portfolio 持仓管理模块的 TypeScript 类型定义，包含持仓、交易记录和分析聚合的数据结构。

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

export interface PortfolioSummary {
  total_assets: number
  total_market_value: number
  available_cash: number
  total_pnl: number
  total_pnl_pct: number
  position_count: number
  total_position_ratio: number
}

export interface DistributionItem {
  name: string
  value: number
}

export interface MonthlyReturn {
  month: string
  return_pct: number
}

export interface PortfolioAnalysis {
  summary: PortfolioSummary
  holdings: HoldingRecord[]
  position_distribution: DistributionItem[]
  industry_distribution: DistributionItem[]
  equity_curve: [string, number][]
  drawdown_curve: [string, number][]
  monthly_returns: MonthlyReturn[]
}

export type PortfolioMode = 'live' | 'sim'

export interface HoldingCreate {
  code: string
  name?: string
  buy_date: string
  buy_price: number
  shares: number
  strategy_name?: string
  industry?: string
}

export interface HoldingUpdate {
  current_price?: number
  name?: string
  industry?: string
}

export interface BuyRequest {
  code: string
  name?: string
  buy_date: string
  buy_price: number
  shares: number
  strategy_name?: string
  industry?: string
}

export interface SellRequest {
  code: string
  sell_date: string
  sell_price: number
  shares: number
  exit_reason?: string
}
