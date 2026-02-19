// ABOUTME: 回测对比指标表组件，并列展示各回测核心指标并高亮最优值。
// Feature #71: 指标对比表并列展示各回测核心指标，高亮每个指标的最优值。

import { Table } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { BacktestCompareItem } from '../../types/comparison'

/** 指标中文名称映射。 */
const METRIC_LABELS: Record<string, string> = {
  total_return: '总收益率',
  annualized_return: '年化收益率',
  win_rate: '胜率',
  max_drawdown: '最大回撤',
  sharpe_ratio: '夏普比率',
  total_trades: '总交易次数',
  winning_trades: '盈利交易数',
  losing_trades: '亏损交易数',
  avg_return_per_trade: '平均每笔收益',
  avg_holding_days: '平均持仓天数',
  profit_factor: '盈亏比',
}

/** Feature #71: 越小越好的指标列表。 */
const SMALLER_IS_BETTER = ['max_drawdown', 'losing_trades']

/** Feature #71: 越大越好的指标列表。 */
const LARGER_IS_BETTER = [
  'total_return', 'annualized_return', 'win_rate', 'sharpe_ratio',
  'profit_factor', 'winning_trades',
]

/** 格式化指标值显示。 */
function formatMetricValue(key: string, value: number | undefined): string {
  if (value === undefined || value === null) return '-'
  if (['total_return', 'annualized_return', 'win_rate', 'max_drawdown', 'avg_return_per_trade'].includes(key)) {
    return `${(value * 100).toFixed(2)}%`
  }
  if (key === 'avg_holding_days') return value.toFixed(1)
  if (key === 'sharpe_ratio' || key === 'profit_factor') return value.toFixed(2)
  return String(value)
}

interface MetricRowData {
  key: string
  metric: string
  [resultKey: string]: string | number | boolean | undefined
}

interface ComparisonMetricsTableProps {
  /** 对比的回测数据列表 */
  items: BacktestCompareItem[]
  /** 指标名称列表 */
  metricKeys: string[]
}

/**
 * Feature #71: 指标对比表组件。
 *
 * - Ant Design Table，行为指标、列为各回测结果
 * - 每行高亮最优值（绿色加粗）
 */
function ComparisonMetricsTable({ items, metricKeys }: ComparisonMetricsTableProps) {
  // 构建表格列
  const columns: ColumnsType<MetricRowData> = [
    {
      title: '指标',
      dataIndex: 'metric',
      key: 'metric',
      fixed: 'left',
      width: 140,
    },
    ...items.map((item, index) => ({
      title: `${item.strategy} (${item.start_date}~${item.end_date})`,
      dataIndex: `result_${index}`,
      key: `result_${index}`,
      render: (val: string, record: MetricRowData) => {
        const isBest = record[`best_${index}`] === true
        return (
          <span
            data-testid={isBest ? `comparison-best-${record.key}` : undefined}
            style={isBest ? { color: '#52c41a', fontWeight: 'bold' } : undefined}
          >
            {val}
          </span>
        )
      },
    })),
  ]

  // 构建表格数据
  const dataSource: MetricRowData[] = metricKeys.map(key => {
    const row: MetricRowData = {
      key,
      metric: METRIC_LABELS[key] || key,
    }

    const values = items.map(item => item.metrics[key])

    // Feature #71: 计算最优值索引
    let bestIndex = -1
    if (SMALLER_IS_BETTER.includes(key)) {
      // 越小越好（取绝对值最小）
      let bestVal = Infinity
      values.forEach((v, i) => {
        if (v !== undefined && v !== null && Math.abs(v) < bestVal) {
          bestVal = Math.abs(v)
          bestIndex = i
        }
      })
    } else if (LARGER_IS_BETTER.includes(key)) {
      // 越大越好
      let bestVal = -Infinity
      values.forEach((v, i) => {
        if (v !== undefined && v !== null && v > bestVal) {
          bestVal = v
          bestIndex = i
        }
      })
    }

    items.forEach((_, index) => {
      row[`result_${index}`] = formatMetricValue(key, values[index])
      row[`best_${index}`] = index === bestIndex
    })

    return row
  })

  return (
    <div data-testid="comparison-metrics-table">
      <Table
        columns={columns}
        dataSource={dataSource}
        pagination={false}
        size="small"
        bordered
        scroll={{ x: 'max-content' }}
        onRow={(record) => ({
          'data-testid': `comparison-metric-row-${record.key}`,
        } as any)}
      />
    </div>
  )
}

export default ComparisonMetricsTable
