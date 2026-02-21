// ABOUTME: 仪表板首页，展示数据状态卡片、策略状态、最近选股/回测摘要，含数据过期警告和空数据引导。
// Features: #14(数据过期警告), #15(无数据引导), #17(首页数据概览),
//           #18(数据状态卡片), #127(首次加载 < 5 秒)

/** Feature #17: 仪表板首页组件。路由: / */
import { useEffect, useState } from 'react'
import { Alert, Col, Row, Space, Spin, Typography } from 'antd'
import { fetchDashboardOverview } from '../api/dashboard'
import type { DashboardOverviewResponse } from '../types/dashboard'
import DataOutdatedAlert from '../components/dashboard/DataOutdatedAlert'
import EmptyDataGuide from '../components/dashboard/EmptyDataGuide'
import DataStatusCards from '../components/dashboard/DataStatusCards'
import StrategyStatusCard from '../components/dashboard/StrategyStatusCard'
import LatestSelectionCard from '../components/dashboard/LatestSelectionCard'
import LatestBacktestCard from '../components/dashboard/LatestBacktestCard'

/**
 * 仪表板首页组件。
 *
 * 加载 /api/dashboard/overview 后展示：
 * - 数据状态卡片网格（Feature #18）
 * - 数据过期警告横幅（Feature #14）
 * - 无数据引导提示（Feature #15）
 * - 策略状态概览和最近选股/回测摘要
 */
function DashboardPage() {
  const [data, setData] = useState<DashboardOverviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchDashboardOverview()
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (error) {
    return <Alert type="error" message="加载失败" description={error} />
  }

  // 判断是否完全无数据
  const hasNoData = data
    && Object.values(data.data_status).every((s) => !s.synced)
    && !data.latest_selection
    && !data.latest_backtest

  return (
    <Spin spinning={loading}>
      <div data-testid="dashboard-loaded">
        {data && (
          <>
            {/* Feature #14: 数据过期警告 */}
            <DataOutdatedAlert outdated={data.data_outdated} days={data.data_outdated_days} />

            {hasNoData ? (
              /* Feature #15: 无数据引导 */
              <EmptyDataGuide />
            ) : (
              <Space direction="vertical" size={24} style={{ width: '100%' }}>
                {/* Feature #18: 数据状态卡片网格 */}
                <section>
                  <Typography.Title level={4}>数据状态</Typography.Title>
                  <DataStatusCards dataStatus={data.data_status} />
                </section>

                {/* 策略状态 */}
                <section>
                  <Typography.Title level={4}>策略状态</Typography.Title>
                  <StrategyStatusCard
                    strategies={data.strategies}
                    enabledCount={data.enabled_count}
                    totalCount={data.total_count}
                  />
                </section>

                {/* 最近选股/回测摘要 */}
                <Row gutter={[24, 24]}>
                  <Col span={12}>
                    <LatestSelectionCard selection={data.latest_selection} />
                  </Col>
                  <Col span={12}>
                    <LatestBacktestCard backtest={data.latest_backtest} />
                  </Col>
                </Row>
              </Space>
            )}
          </>
        )}
      </div>
    </Spin>
  )
}

export default DashboardPage
