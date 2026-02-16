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
}
