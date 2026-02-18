// ABOUTME: 数据类型状态卡片组件，展示单个数据类型的同步状态、文件数量和最新日期。
// Feature #83: 数据管理页面展示各数据类型的统计信息。
// Feature #84: data/ 目录不存在时显示「未初始化」而非报错。

import { Card, Tag, Typography } from 'antd'
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  DatabaseOutlined,
} from '@ant-design/icons'

interface DataTypeCardProps {
  /** 中文名称，如 "日K线" */
  name: string
  /** 键名，如 "kline" */
  typeName: string
  /** 是否已同步 */
  synced: boolean
  /** 文件数量 */
  count: number
  /** 最新数据日期 */
  latestDate: string | null
}

/**
 * Feature #83/#84: 数据类型状态卡片。
 * 展示同步状态标签、文件数量和最新日期。
 */
function DataTypeCard({ name, typeName, synced, count, latestDate }: DataTypeCardProps) {
  // #84: count === 0 且未同步 → 「未初始化」
  const getStatusTag = () => {
    if (synced) {
      return (
        <Tag color="green" icon={<CheckCircleOutlined />}>
          已同步
        </Tag>
      )
    }
    if (count === 0) {
      return <Tag color="default">未初始化</Tag>
    }
    return (
      <Tag color="orange" icon={<CloseCircleOutlined />}>
        未同步
      </Tag>
    )
  }

  return (
    <Card
      data-testid={`data-type-card-${typeName}`}
      size="small"
      hoverable
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography.Text strong>
          <DatabaseOutlined style={{ marginRight: 8 }} />
          {name}
        </Typography.Text>
        {getStatusTag()}
      </div>
      <div style={{ marginTop: 12, fontSize: 13, color: '#666' }}>
        <div>文件数量: {count}</div>
        <div>最新日期: {latestDate || '无'}</div>
      </div>
    </Card>
  )
}

export default DataTypeCard
