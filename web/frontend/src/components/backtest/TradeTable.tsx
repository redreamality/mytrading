// ABOUTME: 交易明细表组件，支持排序和筛选（盈利/亏损/全部）。
// Feature #66: 按收益率、日期、持仓天数排序，筛选盈利/亏损。

import { useState } from 'react'
import { Table, Select, Card, Typography } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { BacktestTradeItem } from '../../types/backtest'

interface TradeTableProps {
  /** 交易明细列表 */
  trades: BacktestTradeItem[]
}

type FilterType = 'all' | 'profit' | 'loss'

/**
 * Feature #66: 交易明细表组件。
 * 支持按收益率、卖出日期、持仓天数排序，以及盈利/亏损筛选。
 */
function TradeTable({ trades }: TradeTableProps) {
  const [filter, setFilter] = useState<FilterType>('all')

  const filteredTrades = trades.filter(t => {
    if (filter === 'profit') return t.return > 0
    if (filter === 'loss') return t.return <= 0
    return true
  })

  const columns: ColumnsType<BacktestTradeItem> = [
    { title: '代码', dataIndex: 'code', key: 'code', width: 80 },
    {
      title: '买入日期', dataIndex: 'buy_date', key: 'buy_date', width: 110,
      sorter: (a, b) => a.buy_date.localeCompare(b.buy_date),
    },
    {
      title: '买入价', dataIndex: 'buy_price', key: 'buy_price', width: 90,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '卖出日期', dataIndex: 'sell_date', key: 'sell_date', width: 110,
      sorter: (a, b) => a.sell_date.localeCompare(b.sell_date),
      defaultSortOrder: 'descend' as const,
    },
    {
      title: '卖出价', dataIndex: 'sell_price', key: 'sell_price', width: 90,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '收益率', dataIndex: 'return', key: 'return', width: 90,
      sorter: (a, b) => a.return - b.return,
      render: (v: number) => (
        <span style={{ color: v > 0 ? '#52c41a' : v < 0 ? '#ff4d4f' : undefined }}>
          {(v * 100).toFixed(2)}%
        </span>
      ),
    },
    {
      title: '持仓天数', dataIndex: 'holding_days', key: 'holding_days', width: 90,
      sorter: (a, b) => a.holding_days - b.holding_days,
    },
    { title: '退出原因', dataIndex: 'exit_reason', key: 'exit_reason', width: 100 },
  ]

  return (
    <Card style={{ marginBottom: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <Typography.Text strong>交易明细</Typography.Text>
        <Select
          data-testid="trade-filter-select"
          value={filter}
          onChange={setFilter}
          style={{ width: 120 }}
          size="small"
          options={[
            { value: 'all', label: '全部' },
            { value: 'profit', label: '盈利' },
            { value: 'loss', label: '亏损' },
          ]}
        />
      </div>
      <div data-testid="trade-table">
        <Table<BacktestTradeItem>
          columns={columns}
          dataSource={filteredTrades}
          rowKey={(r, i) => `${r.code}-${r.buy_date}-${i}`}
          size="small"
          pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `共 ${t} 笔` }}
          scroll={{ x: 760 }}
        />
      </div>
    </Card>
  )
}

export default TradeTable
