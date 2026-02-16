import type { ReactNode } from 'react'
import { Card, Col, Row, Tag, Typography } from 'antd'
import {
  LineChartOutlined,
  BarChartOutlined,
  FundOutlined,
  AccountBookOutlined,
  AppstoreOutlined,
  PieChartOutlined,
} from '@ant-design/icons'
import type { DataTypeStatus } from '../../types/dashboard'

const DATA_TYPE_CONFIG: Record<string, { label: string; icon: ReactNode }> = {
  kline: { label: '日K线', icon: <LineChartOutlined /> },
  weekly: { label: '周K线', icon: <BarChartOutlined /> },
  index: { label: '大盘指数', icon: <FundOutlined /> },
  financial: { label: '财务数据', icon: <AccountBookOutlined /> },
  sector: { label: '板块数据', icon: <AppstoreOutlined /> },
  mktcap: { label: '市值快照', icon: <PieChartOutlined /> },
}

interface DataStatusCardsProps {
  dataStatus: Record<string, DataTypeStatus>
}

function DataStatusCards({ dataStatus }: DataStatusCardsProps) {
  const entries = Object.entries(DATA_TYPE_CONFIG)

  return (
    <Row gutter={[16, 16]}>
      {entries.map(([key, config]) => {
        const status = dataStatus[key]
        return (
          <Col span={8} key={key}>
            <Card
              size="small"
              data-testid="data-status-card"
              style={{ boxShadow: '0 1px 2px rgba(0,0,0,0.06)' }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <span style={{ fontSize: 18 }}>{config.icon}</span>
                <Typography.Text strong>{config.label}</Typography.Text>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <div>
                  {status?.synced ? (
                    <Tag color="green">已同步</Tag>
                  ) : (
                    <Tag color="default">未同步</Tag>
                  )}
                </div>
                <Typography.Text type="secondary">
                  {status?.count ? `${status.count} 个文件` : '暂无数据'}
                </Typography.Text>
                {status?.latest_date && (
                  <Typography.Text type="secondary">
                    最新: {status.latest_date}
                  </Typography.Text>
                )}
              </div>
            </Card>
          </Col>
        )
      })}
    </Row>
  )
}

export default DataStatusCards
