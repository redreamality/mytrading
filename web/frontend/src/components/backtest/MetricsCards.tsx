// ABOUTME: 回测绩效指标卡片组件，以网格布局展示 11 个指标。
// Feature #62: 展示 11 个指标。
// Feature #68: 网格布局，盈利绿色/亏损红色。

import { Card, Empty } from 'antd'
import type { BacktestMetricsDetail } from '../../types/backtest'

/** 单个指标的展示配置。 */
interface MetricConfig {
  key: keyof BacktestMetricsDetail
  label: string
  format: 'pct' | 'num' | 'int'
  colored: boolean
  invertColor?: boolean
}

/** 11 个指标的配置列表。 */
const METRIC_CONFIGS: MetricConfig[] = [
  { key: 'total_return', label: '总收益率', format: 'pct', colored: true },
  { key: 'annualized_return', label: '年化收益率', format: 'pct', colored: true },
  { key: 'win_rate', label: '胜率', format: 'pct', colored: false },
  { key: 'max_drawdown', label: '最大回撤', format: 'pct', colored: true, invertColor: true },
  { key: 'sharpe_ratio', label: '夏普比率', format: 'num', colored: true },
  { key: 'total_trades', label: '总交易次数', format: 'int', colored: false },
  { key: 'winning_trades', label: '盈利交易数', format: 'int', colored: false },
  { key: 'losing_trades', label: '亏损交易数', format: 'int', colored: false },
  { key: 'avg_return_per_trade', label: '平均每笔收益', format: 'pct', colored: true },
  { key: 'avg_holding_days', label: '平均持仓天数', format: 'num', colored: false },
  { key: 'profit_factor', label: '盈亏比', format: 'num', colored: true },
]

/** 格式化指标值，null/undefined 时显示 "--"。 */
function formatValue(value: number | null | undefined, format: string): string {
  if (value == null) return '--'
  if (format === 'pct') return `${(value * 100).toFixed(2)}%`
  if (format === 'int') return String(Math.round(value))
  return value.toFixed(2)
}

/** 获取指标颜色，null 时不着色。 */
function getColor(value: number | null | undefined, colored: boolean, invertColor?: boolean): string | undefined {
  if (!colored || value == null) return undefined
  const effectiveValue = invertColor ? -value : value
  if (effectiveValue > 0) return '#52c41a'
  if (effectiveValue < 0) return '#ff4d4f'
  return undefined
}

interface MetricsCardsProps {
  /** Feature #62: 完整绩效指标数据。 */
  metrics: BacktestMetricsDetail | undefined
}

/**
 * Feature #62/#68: 绩效指标卡片网格组件。
 * 以 CSS Grid 展示 11 个绩效指标，正值绿色、负值红色。
 */
function MetricsCards({ metrics }: MetricsCardsProps) {
  if (!metrics) {
    return <Empty data-testid="no-trades-message" description="暂无指标数据" />
  }

  return (
    // 外层 wrapper 用于 E2E 测试定位整个指标卡片区域
    <div data-testid="metrics-cards">
    <div
      data-testid="metrics-grid"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: 12,
        marginBottom: 24,
      }}
    >
      {METRIC_CONFIGS.map(config => {
        const value = metrics[config.key] as number
        const color = getColor(value, config.colored, config.invertColor)
        return (
          <Card
            key={config.key}
            data-testid={`metric-card-${config.key}`}
            size="small"
            style={{ textAlign: 'center' }}
          >
            <div style={{ fontSize: 12, color: '#999', marginBottom: 4 }}>
              {config.label}
            </div>
            <div
              data-testid={`metric-value-${config.key}`}
              style={{ fontSize: 20, fontWeight: 600, color }}
            >
              {formatValue(value, config.format)}
            </div>
          </Card>
        )
      })}
    </div>
    </div>
  )
}

export default MetricsCards
