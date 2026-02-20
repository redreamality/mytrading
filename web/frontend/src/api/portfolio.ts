// ABOUTME: Portfolio 持仓管理模块的前端 API 调用封装，包括持仓 CRUD、买卖操作、交易记录和分析聚合。

import type {
  HoldingRecord,
  HoldingCreate,
  HoldingUpdate,
  ClosedTradeRecord,
  BuyRequest,
  SellRequest,
  PortfolioAnalysis,
  PortfolioMode,
} from '../types/portfolio'

const BASE = '/api/portfolio'

/**
 * 获取当前持仓列表。
 * Feature #116: GET /api/portfolio/holdings
 */
export async function fetchHoldings(mode: PortfolioMode = 'live'): Promise<HoldingRecord[]> {
  const response = await fetch(`${BASE}/holdings?mode=${mode}`)
  if (!response.ok) {
    throw new Error(`获取持仓列表失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 创建持仓记录。
 * Feature #116: POST /api/portfolio/holdings
 */
export async function createHolding(mode: PortfolioMode, data: HoldingCreate): Promise<HoldingRecord> {
  const response = await fetch(`${BASE}/holdings?mode=${mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.message || `创建持仓失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 更新持仓记录。
 * Feature #116: PUT /api/portfolio/holdings/{code}
 */
export async function updateHolding(mode: PortfolioMode, code: string, data: HoldingUpdate): Promise<HoldingRecord> {
  const response = await fetch(`${BASE}/holdings/${code}?mode=${mode}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    throw new Error(`更新持仓失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 删除持仓记录。
 * Feature #116: DELETE /api/portfolio/holdings/{code}
 */
export async function deleteHolding(mode: PortfolioMode, code: string): Promise<void> {
  const response = await fetch(`${BASE}/holdings/${code}?mode=${mode}`, {
    method: 'DELETE',
  })
  if (!response.ok) {
    throw new Error(`删除持仓失败: ${response.status}`)
  }
}

/**
 * 记录买入操作。
 * Feature #117: POST /api/portfolio/buy
 */
export async function recordBuy(mode: PortfolioMode, data: BuyRequest): Promise<HoldingRecord> {
  const response = await fetch(`${BASE}/buy?mode=${mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.message || `买入失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 记录卖出操作。
 * Feature #117: POST /api/portfolio/sell
 */
export async function recordSell(mode: PortfolioMode, data: SellRequest): Promise<ClosedTradeRecord> {
  const response = await fetch(`${BASE}/sell?mode=${mode}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!response.ok) {
    const err = await response.json().catch(() => ({}))
    throw new Error(err.message || `卖出失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取已平仓交易列表。
 * Feature #117: GET /api/portfolio/trades
 */
export async function fetchTrades(mode: PortfolioMode = 'live'): Promise<ClosedTradeRecord[]> {
  const response = await fetch(`${BASE}/trades?mode=${mode}`)
  if (!response.ok) {
    throw new Error(`获取交易记录失败: ${response.status}`)
  }
  return response.json()
}

/**
 * 获取持仓分析聚合数据。
 * Feature #118: GET /api/portfolio/analysis
 */
export async function fetchAnalysis(mode: PortfolioMode = 'live'): Promise<PortfolioAnalysis> {
  const response = await fetch(`${BASE}/analysis?mode=${mode}`)
  if (!response.ok) {
    throw new Error(`获取持仓分析失败: ${response.status}`)
  }
  return response.json()
}
