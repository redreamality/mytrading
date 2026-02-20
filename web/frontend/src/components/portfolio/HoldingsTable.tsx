// ABOUTME: 持仓表格组件，展示当前持仓列表，支持编辑/卖出/删除操作。
// Feature #120: 前端持仓概览（表格）

import { Table, Button, Space, Empty, Popconfirm } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import type { HoldingRecord } from '../../types/portfolio'

interface HoldingsTableProps {
  holdings: HoldingRecord[]
  onSell?: (code: string) => void
  onDelete?: (code: string) => void
}

function HoldingsTable({ holdings, onSell, onDelete }: HoldingsTableProps) {
  const columns: ColumnsType<HoldingRecord> = [
    { title: '代码', dataIndex: 'code', key: 'code', width: 90 },
    { title: '名称', dataIndex: 'name', key: 'name', width: 100 },
    {
      title: '买入价',
      dataIndex: 'buy_price',
      key: 'buy_price',
      width: 90,
      render: (v: number) => v.toFixed(2),
    },
    {
      title: '现价',
      dataIndex: 'current_price',
      key: 'current_price',
      width: 90,
      render: (v: number) => v > 0 ? v.toFixed(2) : '-',
    },
    {
      title: '浮动盈亏(元)',
      dataIndex: 'unrealized_pnl',
      key: 'unrealized_pnl',
      width: 120,
      render: (v: number) => (
        <span style={{ color: v > 0 ? '#52c41a' : v < 0 ? '#ff4d4f' : '#999' }}>
          {v > 0 ? '+' : ''}{v.toFixed(2)}
        </span>
      ),
    },
    {
      title: '浮动盈亏(%)',
      dataIndex: 'unrealized_pnl_pct',
      key: 'unrealized_pnl_pct',
      width: 120,
      render: (v: number) => (
        <span style={{ color: v > 0 ? '#52c41a' : v < 0 ? '#ff4d4f' : '#999' }}>
          {v > 0 ? '+' : ''}{(v * 100).toFixed(2)}%
        </span>
      ),
    },
    {
      title: '仓位比例',
      dataIndex: 'position_ratio',
      key: 'position_ratio',
      width: 90,
      render: (v: number) => `${(v * 100).toFixed(1)}%`,
    },
    {
      title: '操作',
      key: 'action',
      width: 150,
      render: (_: unknown, record: HoldingRecord) => (
        <Space size="small">
          <Button
            type="link"
            size="small"
            data-testid={`sell-btn-${record.code}`}
            onClick={() => onSell?.(record.code)}
          >
            卖出
          </Button>
          <Popconfirm
            title="确认删除该持仓？"
            onConfirm={() => onDelete?.(record.code)}
            okText="确认"
            cancelText="取消"
          >
            <Button type="link" size="small" danger data-testid={`delete-btn-${record.code}`}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  if (holdings.length === 0) {
    return (
      <div data-testid="holdings-table">
        <Empty description="暂无持仓" />
      </div>
    )
  }

  return (
    <div data-testid="holdings-table">
      <Table
        columns={columns}
        dataSource={holdings}
        rowKey="code"
        bordered
        size="small"
        pagination={false}
        scroll={{ x: 800 }}
      />
    </div>
  )
}

export default HoldingsTable
