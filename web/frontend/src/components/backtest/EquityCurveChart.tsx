// ABOUTME: 权益曲线交互式图表，使用 ECharts 实现缩放和 hover 查看。
// Feature #63: 权益曲线支持缩放和 hover 查看日期与净值。

import ReactECharts from 'echarts-for-react'
import { Card } from 'antd'

interface EquityCurveChartProps {
  /** 权益曲线数据 [[date, value], ...] */
  equityCurve: [string, number][]
}

/**
 * Feature #63: 权益曲线图组件。
 * 使用 ECharts 折线图，支持 dataZoom 缩放和 tooltip hover。
 */
function EquityCurveChart({ equityCurve }: EquityCurveChartProps) {
  // Feature #111: 容错处理 — equity_curve 缺失时不崩溃
  if (!equityCurve || equityCurve.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="equity-curve-empty" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无权益曲线数据
        </div>
      </Card>
    )
  }

  const dates = equityCurve.map(item => item[0])
  const values = equityCurve.map(item => item[1])

  const option = {
    title: { text: '权益曲线', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: {
      trigger: 'axis' as const,
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        return `${p.axisValue}<br/>净值: ${Number(p.value).toLocaleString()}`
      },
    },
    xAxis: {
      type: 'category' as const,
      data: dates,
      axisLabel: { fontSize: 11 },
    },
    yAxis: {
      type: 'value' as const,
      axisLabel: { fontSize: 11 },
    },
    series: [{
      type: 'line',
      data: values,
      smooth: true,
      lineStyle: { width: 2, color: '#1890ff' },
      areaStyle: { color: 'rgba(24,144,255,0.1)' },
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
      <div data-testid="equity-curve-chart">
        <ReactECharts option={option} style={{ height: 350 }} />
      </div>
    </Card>
  )
}

export default EquityCurveChart
