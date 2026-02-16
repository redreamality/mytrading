import { Card, Col, Divider, List, Row, Statistic, Tag, Typography } from 'antd'
import type { StrategyInfo } from '../../types/dashboard'

interface StrategyStatusCardProps {
  strategies: StrategyInfo[]
  enabledCount: number
  totalCount: number
}

function StrategyStatusCard({ strategies, enabledCount, totalCount }: StrategyStatusCardProps) {
  return (
    <Card title="策略状态" data-testid="strategy-status-card">
      <Row gutter={16}>
        <Col span={8}>
          <Statistic title="已启用" value={enabledCount} suffix={`/ ${totalCount}`} />
        </Col>
      </Row>
      {strategies.length > 0 && (
        <>
          <Divider />
          <List
            size="small"
            dataSource={strategies}
            renderItem={(item) => (
              <List.Item>
                <Tag color={item.enabled ? 'green' : 'default'}>
                  {item.enabled ? '启用' : '禁用'}
                </Tag>
                <span>{item.name}</span>
                <Typography.Text type="secondary"> — {item.description}</Typography.Text>
              </List.Item>
            )}
          />
        </>
      )}
    </Card>
  )
}

export default StrategyStatusCard
