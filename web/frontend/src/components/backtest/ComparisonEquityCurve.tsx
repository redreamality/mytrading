// ABOUTME: 回测对比权益曲线叠加图组件，使用 ECharts 绘制多条权益曲线并支持不同日期范围。
// Feature #70: 每条曲线颜色不同，有图例标注。
// Feature #73: 各自以自身时间范围绘制曲线。

import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'
import type { BacktestCompareItem } from '../../types/comparison'

/** Feature #70: 预定义调色板（4 种颜色，足够 2~4 条曲线）。 */
const COLOR_PALETTE = ['#1890ff', '#52c41a', '#faad14', '#ff4d4f']

interface ComparisonEquityCurveProps {
  /** 对比的回测数据列表 */
  items: BacktestCompareItem[]
}

/**
 * Feature #70, #73: 回测对比权益曲线叠加图。
 *
 * 使用 ECharts 折线图绘制多条权益曲线：
 * - 每条曲线使用不同颜色
 * - 有 legend 标注策略名 + 日期范围
 * - 使用 xAxis.type: 'time' 支持不同日期范围的曲线
 * - 包含 dataZoom 缩放和 tooltip
 */
function ComparisonEquityCurve({ items }: ComparisonEquityCurveProps) {
  const chartRef = useRef<HTMLDivElement>(null)
  const chartInstance = useRef<echarts.ECharts | null>(null)

  useEffect(() => {
    if (!chartRef.current || items.length === 0) return

    if (!chartInstance.current) {
      chartInstance.current = echarts.init(chartRef.current)
    }

    const series = items.map((item, index) => ({
      name: `${item.strategy} (${item.start_date}~${item.end_date})`,
      type: 'line' as const,
      showSymbol: false,
      smooth: true,
      lineStyle: { width: 2 },
      color: COLOR_PALETTE[index % COLOR_PALETTE.length],
      data: item.equity_curve.map(([date, value]) => [date, value]),
    }))

    const option: echarts.EChartsOption = {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
      },
      legend: {
        data: series.map(s => s.name),
        bottom: 40,
      },
      grid: {
        left: 80,
        right: 30,
        top: 20,
        bottom: 100,
      },
      xAxis: {
        type: 'time',
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          formatter: (val: number) => val.toLocaleString(),
        },
      },
      dataZoom: [
        { type: 'inside', start: 0, end: 100 },
        { type: 'slider', start: 0, end: 100, bottom: 10 },
      ],
      series,
    }

    chartInstance.current.setOption(option, true)

    const handleResize = () => chartInstance.current?.resize()
    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
    }
  }, [items])

  useEffect(() => {
    return () => {
      chartInstance.current?.dispose()
      chartInstance.current = null
    }
  }, [])

  return (
    <div
      data-testid="comparison-equity-chart"
      ref={chartRef}
      style={{ width: '100%', minHeight: 350, height: 400 }}
    />
  )
}

export default ComparisonEquityCurve
