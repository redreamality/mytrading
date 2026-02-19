// ABOUTME: 回测对比结果展示页面，包含权益曲线叠加图和指标对比表。
// Feature #70: 权益曲线叠加图
// Feature #71: 指标对比表
// Feature #73: 不同日期范围各自绘制曲线

import { useState, useEffect } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'
import { Typography, Card, Spin, Alert, Button, Space } from 'antd'
import { ArrowLeftOutlined } from '@ant-design/icons'
import { compareBacktestResults } from '../api/backtest'
import type { BacktestCompareResponse } from '../types/comparison'
import ComparisonEquityCurve from '../components/backtest/ComparisonEquityCurve'
import ComparisonMetricsTable from '../components/backtest/ComparisonMetricsTable'

/**
 * Feature #70, #71, #73: 回测对比结果展示页面。
 *
 * 从 URL query params 解析回测 IDs，调用对比 API，展示：
 * 1. ComparisonEquityCurve - 权益曲线叠加图
 * 2. ComparisonMetricsTable - 指标对比表
 */
function BacktestComparisonPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const ids = searchParams.get('ids')?.split(',').filter(Boolean) ?? []

  const [data, setData] = useState<BacktestCompareResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (ids.length < 2) {
      setError('至少需要 2 个回测 ID 进行对比')
      setLoading(false)
      return
    }

    setLoading(true)
    setError(null)
    compareBacktestResults(ids)
      .then(resp => setData(resp))
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [searchParams])

  return (
    <div data-testid="comparison-page">
      <Space style={{ marginBottom: 16 }}>
        <Button
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/backtest')}
        >
          返回
        </Button>
        <Typography.Title level={3} style={{ margin: 0 }}>
          回测对比分析
        </Typography.Title>
      </Space>

      {loading && (
        <div data-testid="comparison-loading" style={{ textAlign: 'center', padding: 48 }}>
          <Spin size="large" />
          <div style={{ marginTop: 16 }}>
            <Typography.Text>加载对比数据...</Typography.Text>
          </div>
        </div>
      )}

      {error && (
        <Alert
          data-testid="comparison-error"
          type="error"
          message="对比失败"
          description={error}
          showIcon
        />
      )}

      {data && !loading && (
        <Space direction="vertical" size={16} style={{ width: '100%' }}>
          <Card title="权益曲线对比">
            <ComparisonEquityCurve items={data.items} />
          </Card>

          <Card title="指标对比">
            <ComparisonMetricsTable
              items={data.items}
              metricKeys={data.metric_keys}
            />
          </Card>
        </Space>
      )}
    </div>
  )
}

export default BacktestComparisonPage
