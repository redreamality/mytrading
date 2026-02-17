import type { KlineResponse } from '../types/kline'

export async function fetchKline(
  code: string,
  strategy?: string,
  days?: number,
): Promise<KlineResponse> {
  const params = new URLSearchParams()
  if (strategy) params.set('strategy', strategy)
  if (days) params.set('days', String(days))
  const qs = params.toString()
  const url = `/api/kline/${code}${qs ? '?' + qs : ''}`
  const resp = await fetch(url)
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}))
    throw new Error(body.message || `K 线数据加载失败 (${resp.status})`)
  }
  return resp.json()
}
