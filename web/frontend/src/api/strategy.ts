// ABOUTME: 策略配置模块的前端 API 调用封装。

import type { StrategyConfigItem } from '../types/strategy'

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
