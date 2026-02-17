import { useMemo } from 'react'
import ReactECharts from 'echarts-for-react'
import type { KlineResponse } from '../../types/kline'

// 主图叠加指标（价格类，与蜡烛图同轴）
const MAIN_INDICATORS = new Set(['BBI', 'ZXDQ', 'ZXDKX'])

// 副图指标（振荡器，独立 grid）
const SUB_INDICATORS = new Set(['K', 'D', 'J', 'DIF'])

interface KlineChartProps {
  data: KlineResponse
  height?: number // 默认 500px
}

export default function KlineChart({ data, height = 500 }: KlineChartProps) {
  const option = useMemo(() => buildOption(data), [data])

  return (
    <div>
      <div data-testid="kline-main-chart" style={{ fontSize: 12, color: '#999', padding: '4px 0' }}>
        主图 · 蜡烛图 + 叠加指标
      </div>
      <div data-testid="kline-chart">
        <ReactECharts
          option={option}
          style={{ height: `${height}px`, width: '100%' }}
          notMerge
          lazyUpdate
        />
      </div>
      <div data-testid="kline-sub-chart" style={{ fontSize: 12, color: '#999', padding: '4px 0' }}>
        副图 · 技术指标
      </div>
    </div>
  )
}

function buildOption(data: KlineResponse) {
  const dates = data.kline_data.map(bar => bar.date)
  const ohlc = data.kline_data.map(bar => [bar.open, bar.close, bar.low, bar.high])

  // 分类指标
  const mainIndicators = data.indicators.filter(ind => MAIN_INDICATORS.has(ind.name))
  const subIndicators = data.indicators.filter(ind => SUB_INDICATORS.has(ind.name))

  // 信号标注
  const signalMarkLine = buildSignalMarkLine(data.signal_date)
  const signalMarkPoint = buildSignalMarkPoint(data)

  // 主图指标线
  const mainIndicatorSeries = mainIndicators.map(ind => ({
    type: 'line' as const,
    name: ind.name,
    data: ind.values,
    xAxisIndex: 0,
    yAxisIndex: 0,
    smooth: true,
    symbol: 'none',
    lineStyle: { width: 1.5 },
  }))

  // 副图指标线
  const subIndicatorSeries = subIndicators.map(ind => ({
    type: 'line' as const,
    name: ind.name,
    data: ind.values,
    xAxisIndex: 1,
    yAxisIndex: 1,
    smooth: true,
    symbol: 'none',
    lineStyle: { width: 1.5 },
  }))

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
    },
    axisPointer: {
      link: [{ xAxisIndex: 'all' }],
    },
    legend: {
      data: [
        ...mainIndicators.map(i => i.name),
        ...subIndicators.map(i => i.name),
      ],
      top: 0,
      left: 'center',
      textStyle: { fontSize: 11 },
    },
    grid: [
      { left: '8%', right: '4%', top: '8%', height: '52%' },
      { left: '8%', right: '4%', top: '68%', height: '25%' },
    ],
    xAxis: [
      {
        type: 'category' as const,
        data: dates,
        gridIndex: 0,
        show: false,
        boundaryGap: true,
        axisLine: { onZero: false },
      },
      {
        type: 'category' as const,
        data: dates,
        gridIndex: 1,
        boundaryGap: true,
        axisLabel: { fontSize: 10 },
      },
    ],
    yAxis: [
      {
        scale: true,
        gridIndex: 0,
        splitArea: { show: true },
      },
      {
        scale: true,
        gridIndex: 1,
        splitArea: { show: true },
      },
    ],
    dataZoom: [
      {
        type: 'inside' as const,
        xAxisIndex: [0, 1],
        start: 0,
        end: 100,
      },
    ],
    series: [
      {
        type: 'candlestick' as const,
        name: 'K线',
        data: ohlc,
        xAxisIndex: 0,
        yAxisIndex: 0,
        itemStyle: {
          color: '#ef5350',        // 涨（红色）
          color0: '#26a69a',       // 跌（绿色）
          borderColor: '#ef5350',
          borderColor0: '#26a69a',
        },
        markLine: signalMarkLine,
        markPoint: signalMarkPoint,
      },
      ...mainIndicatorSeries,
      ...subIndicatorSeries,
    ],
  }
}

function buildSignalMarkLine(signalDate: string | null) {
  if (!signalDate) return { data: [] }
  return {
    data: [{ xAxis: signalDate }],
    lineStyle: { color: 'red', type: 'solid' as const, width: 2 },
    symbol: 'none',
    label: {
      show: true,
      formatter: '选股信号',
      position: 'end' as const,
    },
  }
}

function buildSignalMarkPoint(data: KlineResponse) {
  if (!data.signal_date) return { data: [] }

  // 找到信号日期对应的 K 线 bar，取最低价做箭头位置
  const signalBar = data.kline_data.find(bar => bar.date === data.signal_date)
  if (!signalBar) return { data: [] }

  return {
    data: [{
      coord: [data.signal_date, signalBar.low * 0.98],
      symbol: 'arrow',
      symbolSize: 15,
      symbolRotate: 0,
      itemStyle: { color: 'red' },
      label: { show: false },
    }],
  }
}
