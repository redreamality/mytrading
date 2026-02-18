// ABOUTME: 策略配置模块的前端 API 调用封装，包括列表、schema 和更新操作。

import type { StrategyConfigItem, StrategySchemaResponse, StrategyUpdateRequest } from '../types/strategy'

/**
 * 获取所有策略配置列表。
 * 对应后端 Feature #74: GET /api/strategies。
 *
 * @returns 策略配置项数组
 * @throws Error 当请求失败时
 */
export async function fetchStrategies(): Promise<StrategyConfigItem[]> {
  const response = await fetch('/api/strategies')
  if (!response.ok) {
    throw new Error(`获取策略列表失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取策略参数 schema。
 * Feature #77: GET /api/strategies/{name}/schema。
 *
 * @param name 策略名称
 * @returns 策略 schema 响应
 * @throws Error 当请求失败时
 */
export async function fetchStrategySchema(name: string): Promise<StrategySchemaResponse> {
  const response = await fetch(`/api/strategies/${name}/schema`)
  if (!response.ok) {
    throw new Error(`获取策略 schema 失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 更新策略配置。
 * Feature #78: PUT /api/strategies/{name}。
 *
 * @param name 策略名称
 * @param data 更新请求体
 * @returns 更新后的策略配置项
 * @throws Error 当请求失败时
 */
export async function updateStrategy(name: string, data: StrategyUpdateRequest): Promise<StrategyConfigItem> {
  const response = await fetch(`/api/strategies/${name}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    throw new Error(`保存策略配置失败: ${response.status}`)
  }
  return response.json()
}
