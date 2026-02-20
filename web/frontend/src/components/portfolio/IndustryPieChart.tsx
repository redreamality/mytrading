// ABOUTME: 行业分布饼图组件，使用 ECharts 展示持仓行业占比。
// Feature #122: 前端持仓分析可视化

import ReactECharts from 'echarts-for-react'
import { Card, Empty } from 'antd'
import type { DistributionItem } from '../../types/portfolio'

interface IndustryPieChartProps {
  data?: DistributionItem[]
}

function IndustryPieChart({ data }: IndustryPieChartProps) {
  if (!data || data.length === 0) {
    return (
      <Card style={{ marginBottom: 16 }}>
        <div data-testid="industry-pie-chart">
          <Empty description="暂无分布数据" />
        </div>
      </Card>
    )
  }

  const option = {
    title: { text: '行业分布', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: {
      trigger: 'item' as const,
      formatter: '{b}: ¥{c} ({d}%)',
    },
    series: [{
      type: 'pie',
      radius: ['40%', '70%'],
      data: data.map(item => ({ name: item.name, value: item.value })),
      emphasis: {
        itemStyle: {
          shadowBlur: 10,
          shadowOffsetX: 0,
          shadowColor: 'rgba(0, 0, 0, 0.5)',
        },
      },
      label: {
        formatter: '{b}\n{d}%',
        fontSize: 11,
      },
    }],
  }

  return (
    <Card style={{ marginBottom: 16 }}>
      <div data-testid="industry-pie-chart">
        <ReactECharts option={option} style={{ height: 350 }} />
      </div>
    </Card>
  )
}

export default IndustryPieChart
