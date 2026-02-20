// ABOUTME: 持仓权益曲线组件，使用 ECharts 折线图展示权益变化。
// Feature #122: 前端持仓分析可视化

import ReactECharts from 'echarts-for-react'
import { Card } from 'antd'

interface PortfolioEquityCurveProps {
  data?: [string, number][]
}

function PortfolioEquityCurve({ data }: PortfolioEquityCurveProps) {
  if (!data || data.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="portfolio-equity-curve" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无权益曲线数据
        </div>
      </Card>
    )
  }

  const dates = data.map(item => item[0])
  const values = data.map(item => item[1])

  const option = {
    title: { text: '权益曲线', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: {
      trigger: 'axis' as const,
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        return `${p.axisValue}<br/>权益: ¥${Number(p.value).toLocaleString()}`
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
    grid: { left: 80, right: 20, top: 40, bottom: 60 },
  }

  return (
    <Card style={{ marginBottom: 16 }}>
      <div data-testid="portfolio-equity-curve">
        <ReactECharts option={option} style={{ height: 350 }} />
      </div>
    </Card>
  )
}

export default PortfolioEquityCurve
