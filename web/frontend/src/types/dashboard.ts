export interface DataTypeStatus {
  synced: boolean
  count: number
  latest_date: string | null
}

export interface StrategyInfo {
  name: string
  description: string
  enabled: boolean
}

export interface LatestSelectionSummary {
  date: string
  strategy: string
  stock_count: number
}

export interface LatestBacktestSummary {
  strategy_name: string
  total_return: number
  date_range: string
}

export interface DashboardOverviewResponse {
  data_status: Record<string, DataTypeStatus>
  latest_trading_date: string | null
  strategies: StrategyInfo[]
  enabled_count: number
  total_count: number
  latest_selection: LatestSelectionSummary | null
  latest_backtest: LatestBacktestSummary | null
  data_outdated: boolean
  data_outdated_days: number
}
