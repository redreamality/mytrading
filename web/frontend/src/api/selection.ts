import type {
  StrategyOption,
  SelectionRunRequest,
  SelectionRunResponse,
} from '../types/selection'

export async function fetchStrategies(): Promise<StrategyOption[]> {
  const response = await fetch('/api/selection/strategies')
  if (!response.ok) {
    throw new Error(`获取策略列表失败: ${response.status}`)
  }
  return response.json()
}

export async function runSelection(
  request: SelectionRunRequest,
): Promise<SelectionRunResponse> {
  const response = await fetch('/api/selection/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}))
    throw new Error(errorData.detail || `选股执行失败: ${response.status}`)
  }
  return response.json()
}
