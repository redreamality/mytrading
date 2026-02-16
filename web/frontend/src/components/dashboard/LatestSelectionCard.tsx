import { Button, Card, Empty, Statistic, Row, Col } from 'antd'
import { useNavigate } from 'react-router-dom'
import type { LatestSelectionSummary } from '../../types/dashboard'

interface LatestSelectionCardProps {
  selection: LatestSelectionSummary | null
}

function LatestSelectionCard({ selection }: LatestSelectionCardProps) {
  const navigate = useNavigate()

  return (
    <Card title="最近选股" data-testid="latest-selection-card">
      {selection ? (
        <Row gutter={16}>
          <Col span={8}>
            <Statistic title="选股日期" value={selection.date} />
          </Col>
          <Col span={8}>
            <Statistic title="策略" value={selection.strategy} />
          </Col>
          <Col span={8}>
            <Statistic title="选出股票数" value={selection.stock_count} />
          </Col>
        </Row>
      ) : (
        <Empty
          description="暂无选股记录，点击开始你的第一次选股"
          image={Empty.PRESENTED_IMAGE_SIMPLE}
        >
          <Button type="primary" onClick={() => navigate('/selection')}>
            开始选股
          </Button>
        </Empty>
      )}
    </Card>
  )
}

export default LatestSelectionCard
