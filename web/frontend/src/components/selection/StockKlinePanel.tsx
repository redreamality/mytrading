import { useState, useEffect, useRef, useCallback } from 'react'
import { Spin, Result, Button } from 'antd'
import { fetchKline } from '../../api/kline'
import type { KlineResponse } from '../../types/kline'
import KlineChart from './KlineChart'

interface StockKlinePanelProps {
  code: string
  strategy: string
  visible: boolean
}

export default function StockKlinePanel({ code, strategy, visible }: StockKlinePanelProps) {
  const [loading, setLoading] = useState(false)
  const [data, setData] = useState<KlineResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const loadedRef = useRef(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await fetchKline(code, strategy, 60)
      setData(resp)
      loadedRef.current = true
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : '数据加载失败'
      setError(message)
    } finally {
      setLoading(false)
    }
  }, [code, strategy])

  useEffect(() => {
    if (visible && !loadedRef.current) {
      loadData()
    }
  }, [visible, loadData])

  if (!visible) return null

  // 加载中
  if (loading) {
    return (
      <div data-testid="kline-loading" style={{ textAlign: 'center', padding: 24 }}>
        <Spin tip="K 线数据加载中..." />
      </div>
    )
  }

  // 错误 + 重试 (#41)
  if (error) {
    return (
      <div data-testid="kline-error" style={{ textAlign: 'center', padding: 24 }}>
        <Result
          status="error"
          title="数据加载失败"
          subTitle={error}
          extra={
            <Button data-testid="kline-retry-button" onClick={loadData}>
              点击重试
            </Button>
          }
        />
      </div>
    )
  }

  // 成功渲染
  if (data) {
    return (
      <div data-testid="kline-detail-panel">
        <KlineChart data={data} />
      </div>
    )
  }

  return null
}
