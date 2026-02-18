import type {
  StrategyConfigItem,
  BacktestRunRequest,
  BacktestTaskResponse,
  BacktestStatusEvent,
} from '../types/backtest'

export async function fetchStrategiesConfig(): Promise<StrategyConfigItem[]> {
  const response = await fetch('/api/strategies')
  if (!response.ok) {
    throw new Error(`获取策略配置失败: ${response.status}`)
  }
  return response.json()
}

export async function submitBacktest(
  request: BacktestRunRequest,
): Promise<BacktestTaskResponse> {
  const response = await fetch('/api/backtest/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.message || `提交回测失败: ${response.status}`)
  }
  return response.json()
}

export function subscribeBacktestStatus(
  taskId: string,
  onEvent: (event: BacktestStatusEvent) => void,
): EventSource {
  const es = new EventSource(`/api/backtest/status/${taskId}`)
  es.addEventListener('status', (e: MessageEvent) => {
    const data: BacktestStatusEvent = JSON.parse(e.data)
    onEvent(data)
    if (data.status === 'completed' || data.status === 'failed') {
      es.close()
    }
  })
  es.onerror = () => {
    es.close()
  }
  return es
}
