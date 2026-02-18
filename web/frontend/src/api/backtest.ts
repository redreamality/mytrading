// ABOUTME: 回测模块的前端 API 调用封装，包括策略配置获取、回测任务提交、SSE 状态订阅。

import type {
  StrategyConfigItem,
  StrategySchemaResponse,
  BacktestRunRequest,
  BacktestTaskResponse,
  BacktestStatusEvent,
} from '../types/backtest'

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
