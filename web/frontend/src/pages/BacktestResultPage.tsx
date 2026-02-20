// ABOUTME: 回测结果详情页，展示绩效指标、权益曲线、回撤曲线、月度热力图和交易明细。
// Feature #62-68: 回测结果全部展示功能。
// Feature #113: 兼容 start_date/end_date 和 period.start/period.end 两种日期格式。

import { useState, useEffect } from 'react'
import { useParams } from 'react-router-dom'
import { Typography, Spin, Empty, Alert, Row, Col } from 'antd'
import { fetchBacktestResult } from '../api/backtest'
import type { BacktestResultDetail } from '../types/backtest'
import MetricsCards from '../components/backtest/MetricsCards'
import EquityCurveChart from '../components/backtest/EquityCurveChart'
import DrawdownChart from '../components/backtest/DrawdownChart'
import MonthlyHeatmap from '../components/backtest/MonthlyHeatmap'
import TradeTable from '../components/backtest/TradeTable'

/** Feature #113: 从结果中提取日期，兼容 start_date/end_date 和 period.start/period.end 两种格式。 */
function extractDates(result: BacktestResultDetail): { startDate: string; endDate: string } {
  return {
    startDate: result.start_date || result.period?.start || '',
    endDate: result.end_date || result.period?.end || '',
  }
}

/**
 * Feature #62-68: 回测结果详情页。
 * 路由: /backtest/result/:id
 */
function BacktestResultPage() {
  const { id } = useParams<{ id: string }>()
  const [result, setResult] = useState<BacktestResultDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    setError(null)
    fetchBacktestResult(id)
      .then(data => setResult(data))
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) {
    return (
      <div data-testid="result-loading" style={{ textAlign: 'center', padding: 60 }}>
        <Spin size="large" />
        <div style={{ marginTop: 16 }}>加载回测结果...</div>
      </div>
    )
  }

  if (error) {
    return (
      <div data-testid="result-error" style={{ padding: 24 }}>
        <Alert type="error" message="加载失败" description={error} showIcon />
      </div>
    )
  }

  if (!result) return null

  // Feature #67: 无交易时显示提示
  if (result.trades.length === 0) {
    return (
      <div data-testid="backtest-result-page" style={{ padding: 24 }}>
        <Typography.Title level={4}>
          {result.strategy} 回测结果
        </Typography.Title>
        <MetricsCards metrics={result.metrics} />
        <Empty data-testid="no-trades-message" description="回测期间未产生交易" />
      </div>
    )
  }

  return (
    <div data-testid="backtest-result-page" style={{ padding: '0 0 24px' }}>
      <Typography.Title level={4} style={{ marginBottom: 16 }}>
        {result.strategy} 回测结果
        <Typography.Text type="secondary" style={{ fontSize: 14, marginLeft: 12 }}>
          {extractDates(result).startDate} ~ {extractDates(result).endDate}
        </Typography.Text>
      </Typography.Title>

      <MetricsCards metrics={result.metrics} />

      <Row gutter={16}>
        <Col span={24}>
          <EquityCurveChart equityCurve={result.equity_curve} />
        </Col>
        <Col span={24}>
          <DrawdownChart equityCurve={result.equity_curve} />
        </Col>
        <Col span={24}>
          <MonthlyHeatmap trades={result.trades} />
        </Col>
        <Col span={24}>
          <TradeTable trades={result.trades} />
        </Col>
      </Row>
    </div>
  )
}

export default BacktestResultPage
