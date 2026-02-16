export interface StrategyOption {
  name: string
  description: string
  enabled: boolean
}

export interface StockPick {
  code: string
  name: string
  close: number | null
  change_pct: number | null
}

export interface SelectionResultItem {
  strategy: string
  date: string
  stocks: StockPick[]
  total_stocks: number
  elapsed_seconds: number
}

export interface SelectionRunRequest {
  strategies: string[]
  date: string
  adjust: string
}

export interface SelectionRunResponse {
  results: SelectionResultItem[]
  date_adjusted: boolean
  original_date: string | null
  adjusted_date: string | null
}

export interface SelectionHistoryItem {
  id: string
  strategy: string
  date: string
  stock_count: number
  elapsed_seconds: number | null
  created_at: string | null
}

export interface SelectionDetailResponse {
  strategy: string
  date: string
  picks: string[]
  total_stocks: number
  elapsed_seconds: number
}
