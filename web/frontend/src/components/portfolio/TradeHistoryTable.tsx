// ABOUTME: 历史交易记录表格组件，支持排序、筛选（盈利/亏损）和统计汇总。
// Feature #121: 前端历史交易记录表格

import { useState, useMemo } from 'react'
import { Table, Button, Space, Empty, Card, Statistic, Row, Col } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { ClosedTradeRecord } from '../../types/portfolio'

interface TradeHistoryTableProps {
  trades: ClosedTradeRecord[]
}

type FilterType = 'all' | 'profit' | 'loss'

function TradeHistoryTable({ trades }: TradeHistoryTableProps) {
  const [filter, setFilter] = useState<FilterType>('all')

  const filteredTrades = useMemo(() => {
    switch (filter) {
      case 'profit':
        return trades.filter(t => t.return_pct > 0)
      case 'loss':
        return trades.filter(t => t.return_pct < 0)
      default:
        return trades
    }
  }, [trades, filter])

  // 统计
  const stats = useMemo(() => {
    if (trades.length === 0) return null
    const winCount = trades.filter(t => t.return_pct > 0).length
    const winRate = winCount / trades.length
    const avgReturn = trades.reduce((s, t) => s + t.return_pct, 0) / trades.length
    const avgDays = trades.reduce((s, t) => s + t.holding_days, 0) / trades.length
    return {
      total: trades.length,
      winRate,
      avgReturn,
      avgDays: Math.round(avgDays),
    }
  }, [trades])

  const columns: ColumnsType<ClosedTradeRecord> = [
    { title: '代码', dataIndex: 'code', key: 'code', width: 80 },
    { title: '名称', dataIndex: 'name', key: 'name', width: 90 },
    { title: '买入日期', dataIndex: 'buy_date', key: 'buy_date', width: 110 },
    {
      title: '卖出日期',
      dataIndex: 'sell_date',
      key: 'sell_date',
      width: 110,
      defaultSortOrder: 'descend',
      sorter: (a, b) => a.sell_date.localeCompare(b.sell_date),
    },
    {
      title: '买入价',
      dataIndex: 'buy_price',
      key: 'buy_price',
      width: 80,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '卖出价',
      dataIndex: 'sell_price',
      key: 'sell_price',
      width: 80,
      render: (v: number) => v.toFixed(2),
    },
    { title: '股数', dataIndex: 'shares', key: 'shares', width: 70 },
    {
      title: '收益率',
      dataIndex: 'return_pct',
      key: 'return_pct',
      width: 90,
      sorter: (a, b) => a.return_pct - b.return_pct,
      render: (v: number) => (
        <span style={{ color: v > 0 ? '#52c41a' : v < 0 ? '#ff4d4f' : '#999' }}>
          {v > 0 ? '+' : ''}{(v * 100).toFixed(2)}%
        </span>
      ),
    },
    {
      title: '持仓天数',
      dataIndex: 'holding_days',
      key: 'holding_days',
      width: 90,
      sorter: (a, b) => a.holding_days - b.holding_days,
    },
    { title: '策略', dataIndex: 'strategy_name', key: 'strategy_name', width: 80 },
    { title: '退出原因', dataIndex: 'exit_reason', key: 'exit_reason', width: 90 },
  ]

  if (trades.length === 0) {
    return (
      <div data-testid="trade-history-table">
        <Empty description="暂无交易记录" />
      </div>
    )
  }

  return (
    <div data-testid="trade-history-table">
      <Space style={{ marginBottom: 16 }}>
        <Button
          data-testid="trade-filter-all"
          type={filter === 'all' ? 'primary' : 'default'}
          onClick={() => setFilter('all')}
        >
          全部
        </Button>
        <Button
          data-testid="trade-filter-profit"
          type={filter === 'profit' ? 'primary' : 'default'}
          onClick={() => setFilter('profit')}
        >
          盈利
        </Button>
        <Button
          data-testid="trade-filter-loss"
          type={filter === 'loss' ? 'primary' : 'default'}
          onClick={() => setFilter('loss')}
        >
          亏损
        </Button>
      </Space>

      <Table
        columns={columns}
        dataSource={filteredTrades}
        rowKey={(r) => `${r.code}-${r.sell_date}`}
        bordered
        size="small"
        pagination={false}
        scroll={{ x: 1000 }}
      />

      {stats && (
        <Card style={{ marginTop: 16 }} data-testid="trade-stats">
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="总交易笔数" value={stats.total} />
            </Col>
            <Col span={6}>
              <Statistic title="胜率" value={stats.winRate * 100} precision={1} suffix="%" />
            </Col>
            <Col span={6}>
              <Statistic
                title="平均收益"
                value={stats.avgReturn * 100}
                precision={2}
                suffix="%"
                valueStyle={{
                  color: stats.avgReturn > 0 ? '#52c41a' : stats.avgReturn < 0 ? '#ff4d4f' : '#999',
                }}
              />
            </Col>
            <Col span={6}>
              <Statistic title="平均持仓天数" value={stats.avgDays} suffix="天" />
            </Col>
          </Row>
        </Card>
      )}
    </div>
  )
}

export default TradeHistoryTable
