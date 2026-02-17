// 与后端 KlineResponse 对应
export interface KlineBar {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface IndicatorSeries {
  name: string
  values: (number | null)[]
}

export interface KlineResponse {
  code: string
  kline_data: KlineBar[]
  indicators: IndicatorSeries[]
  signal_date: string | null
}
