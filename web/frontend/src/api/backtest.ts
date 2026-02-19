// ABOUTME: 回测模块的前端 API 调用封装，包括策略配置获取、回测任务提交、SSE 状态订阅、历史记录查询、删除和对比。

import type {
  StrategyConfigItem,
  StrategySchemaResponse,
  BacktestRunRequest,
  BacktestTaskResponse,
  BacktestStatusEvent,
  BacktestHistoryResponse,
  BacktestResultDetail,
} from '../types/backtest'
import type { BacktestCompareResponse } from '../types/comparison'

/**
 * 获取所有策略配置列表。
 * 对应后端 Feature #74: GET /api/strategies。
 *
 * @returns 策略配置项数组
 * @throws Error 当请求失败时
 */
export async function fetchStrategiesConfig(): Promise<StrategyConfigItem[]> {
  const response = await fetch('/api/strategies')
  if (!response.ok) {
    throw new Error(`获取策略配置失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取策略参数 schema。
 * 对应后端 Feature #76: GET /api/strategies/{name}/schema。
 *
 * @param name - 策略名称
 * @returns 策略参数 schema 定义
 * @throws Error 当请求失败时（404 表示策略不存在）
 */
export async function fetchStrategySchema(name: string): Promise<StrategySchemaResponse> {
  const response = await fetch(`/api/strategies/${name}/schema`)
  if (!response.ok) {
    throw new Error(`获取策略 schema 失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 提交回测任务。
 * 对应后端 Feature #49: POST /api/backtest/run。
 *
 * @param request - 回测参数（策略、日期范围、资金配置等）
 * @returns 包含 task_id 和初始状态的响应
 * @throws Error 当请求失败时（409 表示重复提交或数据同步中）
 */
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

/**
 * 通过 SSE 订阅回测任务状态推送。
 * 对应后端 Feature #50: GET /api/backtest/status/{task_id}。
 *
 * 当任务完成或失败时自动关闭连接。
 *
 * @param taskId - 回测任务 UUID
 * @param onEvent - 每次收到状态事件时的回调函数
 * @returns EventSource 实例（可手动调用 close() 取消订阅）
 */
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

/**
 * 获取回测历史记录列表。
 * 对应后端 Feature #56-58: GET /api/backtest/history。
 *
 * @param params - 可选筛选/排序参数
 * @returns 回测历史记录列表
 * @throws Error 当请求失败时
 */
export async function fetchBacktestHistory(params?: {
  strategy?: string
  sort_by?: string
  order?: string
}): Promise<BacktestHistoryResponse> {
  const query = new URLSearchParams()
  if (params?.strategy) query.set('strategy', params.strategy)
  if (params?.sort_by) query.set('sort_by', params.sort_by)
  if (params?.order) query.set('order', params.order)
  const url = `/api/backtest/history${query.toString() ? '?' + query : ''}`
  const resp = await fetch(url)
  if (!resp.ok) throw new Error(`获取回测历史失败: ${resp.status}`)
  return resp.json()
}

/**
 * 删除回测记录。
 * 对应后端 Feature #59: DELETE /api/backtest/{result_id}。
 *
 * @param resultId - 回测结果 ID
 * @throws Error 当请求失败时（404 表示记录不存在）
 */
export async function deleteBacktestRecord(resultId: string): Promise<void> {
  const resp = await fetch(`/api/backtest/${resultId}`, { method: 'DELETE' })
  if (!resp.ok) throw new Error(`删除回测记录失败: ${resp.status}`)
}

/**
 * 获取回测结果详情。
 * 对应后端 Feature #62: GET /api/backtest/{result_id}/result。
 *
 * @param resultId - 回测结果 ID
 * @returns 完整回测结果（指标、交易明细、权益曲线）
 * @throws Error 当请求失败时（404 表示结果不存在）
 */
export async function fetchBacktestResult(resultId: string): Promise<BacktestResultDetail> {
  const resp = await fetch(`/api/backtest/${resultId}/result`)
  if (!resp.ok) throw new Error(`获取回测结果失败: ${resp.status}`)
  return resp.json()
}

/**
 * 对比多个回测结果。
 * Feature #69: POST /api/backtest/compare。
 *
 * @param resultIds - 回测结果 ID 列表（2~4 个）
 * @returns 对比数据（各结果的 metrics + equity_curve）
 * @throws Error 当请求失败时
 */
export async function compareBacktestResults(
  resultIds: string[],
): Promise<BacktestCompareResponse> {
  const resp = await fetch('/api/backtest/compare', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ result_ids: resultIds }),
  })
  if (!resp.ok) throw new Error(`回测对比失败: ${resp.status}`)
  return resp.json()
}
