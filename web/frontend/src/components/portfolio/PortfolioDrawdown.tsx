// ABOUTME: 持仓回撤曲线组件，使用 ECharts 面积图展示回撤情况。
// Feature #122: 前端持仓分析可视化

import ReactECharts from 'echarts-for-react'
import { Card } from 'antd'

interface PortfolioDrawdownProps {
  data?: [string, number][]
}

function PortfolioDrawdown({ data }: PortfolioDrawdownProps) {
  if (!data || data.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="portfolio-drawdown-chart" style={{ textAlign: 'center', padding: 40, color: '#999' }}>
          暂无回撤数据
        </div>
      </Card>
    )
  }

  const dates = data.map(item => item[0])
  const values = data.map(item => item[1] * 100) // 转百分比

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
      axisLabel: {
        fontSize: 11,
        formatter: '{value}%',
      },
    },
    series: [{
      type: 'line',
      data: values,
      smooth: true,
      lineStyle: { width: 1, color: '#ff4d4f' },
      areaStyle: { color: 'rgba(255,77,79,0.2)' },
      symbol: 'none',
    }],
    grid: { left: 60, right: 20, top: 40, bottom: 30 },
  }

  return (
    <Card style={{ marginBottom: 16 }}>
      <div data-testid="portfolio-drawdown-chart">
        <ReactECharts option={option} style={{ height: 300 }} />
      </div>
    </Card>
  )
}

export default PortfolioDrawdown
