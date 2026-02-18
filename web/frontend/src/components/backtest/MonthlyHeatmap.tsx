// ABOUTME: 月度收益热力图，以年份×月份矩阵展示，使用 HTML table + 内联样式。
// Feature #65: 颜色红亏绿盈，深浅表示大小。

import { Card, Typography } from 'antd'
import type { BacktestTradeItem } from '../../types/backtest'

interface MonthlyHeatmapProps {
  /** 交易明细列表 */
  trades: BacktestTradeItem[]
}

/** 从交易中计算月度收益。 */
function calcMonthlyReturns(trades: BacktestTradeItem[]): Map<string, number> {
  const monthly = new Map<string, number>()
  for (const trade of trades) {
    const ym = trade.sell_date.substring(0, 7) // "YYYY-MM"
    monthly.set(ym, (monthly.get(ym) || 0) + trade.return)
  }
  return monthly
}

/** 获取热力图背景色。 */
function getHeatColor(value: number | undefined): string {
  if (value === undefined) return '#f5f5f5'
  if (value === 0) return '#fafafa'
  const absVal = Math.min(Math.abs(value), 0.3) // 上限 30%
  const intensity = absVal / 0.3
  if (value > 0) {
    const alpha = 0.15 + intensity * 0.6
    return `rgba(82, 196, 26, ${alpha})`
  }
  const alpha = 0.15 + intensity * 0.6
  return `rgba(255, 77, 79, ${alpha})`
}

const MONTH_LABELS = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']

/**
 * Feature #65: 月度收益热力图组件。
 * 从 trades 计算月度收益并以年份×月份矩阵展示。
 */
function MonthlyHeatmap({ trades }: MonthlyHeatmapProps) {
  const monthly = calcMonthlyReturns(trades)

  // 提取所有年份
  const years = new Set<number>()
  monthly.forEach((_, key) => years.add(Number(key.substring(0, 4))))
  const sortedYears = [...years].sort()

  if (sortedYears.length === 0) {
    return null
  }

  return (
    <Card style={{ marginBottom: 16 }}>
      <Typography.Text strong style={{ display: 'block', marginBottom: 12, textAlign: 'center' }}>
        月度收益热力图
      </Typography.Text>
      <div data-testid="monthly-heatmap" style={{ overflowX: 'auto' }}>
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
                      data-testid={`heatmap-cell-${year}-${i + 1}`}
                      style={{
                        padding: '6px 4px',
                        background: getHeatColor(value),
                        borderBottom: '1px solid #f0f0f0',
                        color: value !== undefined ? '#333' : '#ccc',
                        fontWeight: value !== undefined ? 500 : 400,
                      }}
                    >
                      {value !== undefined ? `${(value * 100).toFixed(1)}%` : '-'}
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

export default MonthlyHeatmap
