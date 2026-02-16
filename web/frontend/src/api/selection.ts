import type {
  StrategyOption,
  SelectionRunRequest,
  SelectionRunResponse,
  SelectionHistoryItem,
  SelectionDetailResponse,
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

export async function fetchHistory(): Promise<SelectionHistoryItem[]> {
  const response = await fetch('/api/selection/history')
  if (!response.ok) {
    throw new Error(`获取选股历史失败: ${response.status}`)
  }
  return response.json()
}

export async function fetchDetail(itemId: string): Promise<SelectionDetailResponse> {
  const response = await fetch(`/api/selection/${itemId}`)
  if (!response.ok) {
    throw new Error(`获取选股详情失败: ${response.status}`)
  }
  return response.json()
}
