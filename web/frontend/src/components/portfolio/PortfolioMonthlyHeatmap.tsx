// ABOUTME: 持仓月度收益热力图组件，以年份×月份矩阵展示月度收益。
// Feature #122: 前端持仓分析可视化

import { Card, Empty, Typography } from 'antd'
import type { MonthlyReturn } from '../../types/portfolio'

interface PortfolioMonthlyHeatmapProps {
  data?: MonthlyReturn[]
}

const MONTH_LABELS = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']

function getHeatColor(value: number | undefined): string {
  if (value === undefined) return '#f5f5f5'
  if (value === 0) return '#fafafa'
  const absVal = Math.min(Math.abs(value), 50000)
  const intensity = absVal / 50000
  if (value > 0) {
    const alpha = 0.15 + intensity * 0.6
    return `rgba(82, 196, 26, ${alpha})`
  }
  const alpha = 0.15 + intensity * 0.6
  return `rgba(255, 77, 79, ${alpha})`
}

function PortfolioMonthlyHeatmap({ data }: PortfolioMonthlyHeatmapProps) {
  if (!data || data.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="portfolio-monthly-heatmap">
          <Empty description="暂无月度收益数据" />
        </div>
      </Card>
    )
  }

  // 构建 map
  const monthly = new Map<string, number>()
  for (const item of data) {
    monthly.set(item.month, item.return_pct)
  }

  const years = new Set<number>()
  monthly.forEach((_, key) => years.add(Number(key.substring(0, 4))))
  const sortedYears = [...years].sort()

  return (
    <Card style={{ marginBottom: 16 }}>
      <Typography.Text strong style={{ display: 'block', marginBottom: 12, textAlign: 'center' }}>
        月度收益热力图
      </Typography.Text>
      <div data-testid="portfolio-monthly-heatmap" style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12, textAlign: 'center' }}>
          <thead>
            <tr>
              <th style={{ padding: '6px 8px', borderBottom: '1px solid #e8e8e8' }}>年份</th>
              {MONTH_LABELS.map((label, i) => (
                <th key={i} style={{ padding: '6px 4px', borderBottom: '1px solid #e8e8e8' }}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sortedYears.map(year => (
              <tr key={year}>
                <td style={{ padding: '6px 8px', fontWeight: 600, borderBottom: '1px solid #f0f0f0' }}>
                  {year}
                </td>
                {Array.from({ length: 12 }, (_, i) => {
                  const key = `${year}-${String(i + 1).padStart(2, '0')}`
                  const value = monthly.get(key)
                  return (
                    <td
                      key={i}
                      style={{
                        padding: '6px 4px',
                        background: getHeatColor(value),
                        borderBottom: '1px solid #f0f0f0',
                        color: value !== undefined ? '#333' : '#ccc',
                        fontWeight: value !== undefined ? 500 : 400,
                      }}
                    >
                      {value !== undefined ? `¥${value.toFixed(0)}` : '-'}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export default PortfolioMonthlyHeatmap
