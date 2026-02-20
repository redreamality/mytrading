// ABOUTME: 持仓汇总卡片组件，展示总资产、总盈亏和可用资金三个统计指标。
// Feature #120: 前端持仓概览（汇总卡片）

import { Card, Col, Row, Statistic } from 'antd'
import type { PortfolioSummary } from '../../types/portfolio'

interface PortfolioSummaryCardsProps {
  summary?: PortfolioSummary
}

function PortfolioSummaryCards({ summary }: PortfolioSummaryCardsProps) {
  if (!summary) return null

  const pnlColor = summary.total_pnl > 0 ? '#52c41a' : summary.total_pnl < 0 ? '#ff4d4f' : '#999'

  return (
    <div data-testid="portfolio-summary-cards" style={{ marginBottom: 16 }}>
      <Row gutter={16}>
        <Col xs={24} sm={12} md={8}>
          <Card>
            <Statistic
              data-testid="total-assets"
              title="总资产"
              value={summary.total_assets}
              precision={2}
              prefix="¥"
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} md={8}>
          <Card>
            <Statistic
              data-testid="total-pnl"
              title="总盈亏"
              value={summary.total_pnl}
              precision={2}
              prefix="¥"
              valueStyle={{ color: pnlColor }}
              suffix={
                <span style={{ fontSize: 14 }}>
                  ({(summary.total_pnl_pct * 100).toFixed(2)}%)
                </span>
              }
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} md={8}>
          <Card>
            <Statistic
              data-testid="available-cash"
              title="可用资金"
              value={summary.available_cash}
              precision={2}
              prefix="¥"
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export default PortfolioSummaryCards
