// ABOUTME: 回撤曲线图，与权益曲线时间轴对齐，由前端计算回撤。
// Feature #64: 由前端根据 equity_curve 计算回撤并展示。

import ReactECharts from 'echarts-for-react'
import { Card } from 'antd'

interface DrawdownChartProps {
  /** 权益曲线数据 [[date, value], ...] */
  equityCurve: [string, number][]
}

/**
 * Feature #64: 回撤曲线图组件。
 * 从 equity_curve 计算回撤百分比，使用 ECharts 区域图展示。
 */
function DrawdownChart({ equityCurve }: DrawdownChartProps) {
  // Feature #112: 容错处理 — equity_curve 缺失时不崩溃
  if (!equityCurve || equityCurve.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="drawdown-chart-empty" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无回撤数据
        </div>
      </Card>
    )
  }

  // 计算回撤序列
  const dates: string[] = []
  const drawdowns: number[] = []
  let peak = -Infinity

  for (const [date, value] of equityCurve) {
    if (value > peak) peak = value
    const dd = peak > 0 ? ((peak - value) / peak) * 100 : 0
    dates.push(date)
    drawdowns.push(-dd) // 负数表示回撤
  }

  const option = {
    title: { text: '回撤曲线', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: {
      trigger: 'axis' as const,
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        return `${p.axisValue}<br/>回撤: ${Number(p.value).toFixed(2)}%`
      },
    },
    xAxis: {
      type: 'category' as const,
      data: dates,
      axisLabel: { fontSize: 11 },
    },
    yAxis: {
      type: 'value' as const,
      axisLabel: { fontSize: 11, formatter: '{value}%' },
    },
    series: [{
      type: 'line',
      data: drawdowns,
      lineStyle: { width: 1.5, color: '#ff4d4f' },
      areaStyle: { color: 'rgba(255,77,79,0.2)' },
      symbol: 'none',
    }],
    dataZoom: [
      { type: 'inside', start: 0, end: 100 },
      { type: 'slider', start: 0, end: 100, height: 20, bottom: 10 },
    ],
    grid: { left: 60, right: 20, top: 40, bottom: 60 },
  }

  return (
    <Card style={{ marginBottom: 16 }}>
      <div data-testid="drawdown-chart">
        <ReactECharts option={option} style={{ height: 300 }} />
      </div>
    </Card>
  )
}

export default DrawdownChart
