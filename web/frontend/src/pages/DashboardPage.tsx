import { Typography } from 'antd'

function DashboardPage() {
  return (
    <div>
      <Typography.Title level={3}>系统概览</Typography.Title>
      <Typography.Paragraph type="secondary">
        仪表板功能开发中，将显示数据状态、策略状态、最近选股/回测摘要。
      </Typography.Paragraph>
    </div>
  )
}

export default DashboardPage
