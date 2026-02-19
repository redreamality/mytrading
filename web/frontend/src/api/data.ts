// ABOUTME: 数据管理模块的前端 API 调用封装，包括同步状态查询、数据状态查询和触发同步。

import type { DataStatusResponse, SyncTriggerResponse } from '../types/data'

/** 数据同步状态响应（增强版）。
 * Feature #87: 新增 stage、elapsed_seconds 字段。
 * Feature #91: 新增 error、failed_reason 字段。
 */
export interface SyncStatusResponse {
  is_syncing: boolean
  message: string
  /** Feature #87: 当前同步阶段名称 */
  stage: string | null
  /** Feature #87: 已耗时秒数 */
  elapsed_seconds: number
  /** Feature #91: 错误信息 */
  error: string | null
  /** Feature #91: 用户友好的失败原因描述 */
  failed_reason: string | null
}

/**
 * 获取数据同步状态。
 * Feature #55: GET /api/data/sync-status。
 */
export async function fetchSyncStatus(): Promise<SyncStatusResponse> {
  const response = await fetch('/api/data/sync-status')
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取各数据类型的同步状态。
 * Feature #83: GET /api/data/status。
 *
 * @returns 六种数据类型状态
 */
export async function fetchDataStatus(): Promise<DataStatusResponse> {
  const response = await fetch('/api/data/status')
  if (!response.ok) {
    throw new Error(`获取数据状态失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 触发全量数据同步。
 * Feature #86: POST /api/data/sync。
 *
 * @returns 同步触发响应
 */
export async function triggerDataSync(): Promise<SyncTriggerResponse> {
  const response = await fetch('/api/data/sync', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
  })
  if (!response.ok) {
    if (response.status === 409) {
      throw new Error('数据同步正在进行中，请稍后再试')
    }
    throw new Error(`触发数据同步失败: ${response.status}`)
  }
  return response.json()
}
