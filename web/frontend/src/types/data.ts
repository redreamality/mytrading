// ABOUTME: 数据管理模块的 TypeScript 类型定义。

/** 单个数据类型的同步状态。 */
export interface DataStatusItem {
  /** 是否已同步 */
  synced: boolean
  /** 文件数量 */
  count: number
  /** 最新数据日期 */
  latest_date: string | null
}

/** GET /api/data/status 响应。 */
export interface DataStatusResponse {
  kline: DataStatusItem
  weekly: DataStatusItem
  index: DataStatusItem
  financial: DataStatusItem
  sector: DataStatusItem
  mktcap: DataStatusItem
  latest_trading_date: string | null
}

/** POST /api/data/sync 响应。 */
export interface SyncTriggerResponse {
  started: boolean
  message: string
}
