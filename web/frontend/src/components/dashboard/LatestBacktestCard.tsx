import { Card, Empty, Statistic, Row, Col } from 'antd'
import type { LatestBacktestSummary } from '../../types/dashboard'

interface LatestBacktestCardProps {
  backtest: LatestBacktestSummary | null
}

function LatestBacktestCard({ backtest }: LatestBacktestCardProps) {
  return (
    <Card title="最近回测" data-testid="latest-backtest-card">
      {backtest ? (
        <Row gutter={16}>
          <Col span={8}>
            <Statistic title="策略" value={backtest.strategy_name} />
          </Col>
          <Col span={8}>
            <Statistic
              title="总收益率"
              value={backtest.total_return}
              precision={2}
              suffix="%"
              valueStyle={{ color: backtest.total_return >= 0 ? '#3f8600' : '#cf1322' }}
            />
          </Col>
          <Col span={8}>
            <Statistic title="日期范围" value={backtest.date_range || '-'} />
          </Col>
        </Row>
      ) : (
        <Empty
          description="暂无回测记录"
          image={Empty.PRESENTED_IMAGE_SIMPLE}
        />
      )}
    </Card>
  )
}

export default LatestBacktestCard
