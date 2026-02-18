export interface StrategyConfigItem {
  name: string
  description: string
  enabled: boolean
  params: Record<string, any>
}

export interface BacktestRunRequest {
  strategy: string
  start_date: string
  end_date: string
  initial_capital: number
  max_positions: number
  position_size: number
  holding_days: number
  stop_loss: number | null
  take_profit: number | null
  strategy_params: Record<string, any> | null
}

export interface BacktestTaskResponse {
  task_id: string
  status: string
}

export interface BacktestStatusEvent {
  status: 'pending' | 'running' | 'completed' | 'failed'
  elapsed_seconds: number
  progress: string | null
  result: any | null
  error: string | null
}
