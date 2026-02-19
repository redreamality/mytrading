// ABOUTME: 回测历史记录列表组件，支持勾选对比。
// Features: #56(历史列表), #57(策略筛选), #58(时间排序), #59(删除), #60(空列表提示), #61(损坏标记), #72(勾选对比)

import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { Table, Select, Tag, Button, Modal, Empty, Space, message } from 'antd'
import { DeleteOutlined, ExclamationCircleOutlined, EyeOutlined, BarChartOutlined } from '@ant-design/icons'
import type { ColumnsType } from 'antd/es/table'
import type { BacktestHistoryItem } from '../../types/backtest'
import { fetchBacktestHistory, deleteBacktestRecord } from '../../api/backtest'

interface BacktestHistoryListProps {
  /** 回测完成后递增该值触发刷新 */
  refreshTrigger?: number
}

/**
 * Feature #56-61, #72: 回测历史记录列表组件。
 *
 * 展示历史回测记录，支持按策略筛选、按时间排序、删除（带二次确认）、
 * 空列表提示、损坏文件标记、勾选对比分析。
 */
function BacktestHistoryList({ refreshTrigger }: BacktestHistoryListProps) {
  const navigate = useNavigate()
  const [records, setRecords] = useState<BacktestHistoryItem[]>([])
  const [loading, setLoading] = useState(false)
  const [filterStrategy, setFilterStrategy] = useState<string | undefined>(undefined)
  // Feature #72: 勾选状态
  const [selectedIds, setSelectedIds] = useState<React.Key[]>([])

  // 加载历史记录
  const loadHistory = useCallback(async () => {
    setLoading(true)
    try {
      const resp = await fetchBacktestHistory({
        strategy: filterStrategy,
      })
      setRecords(resp.records)
    } catch (err: any) {
      message.error(err.message)
    } finally {
      setLoading(false)
    }
  }, [filterStrategy])

  useEffect(() => {
    loadHistory()
  }, [loadHistory, refreshTrigger])

  // Feature #59: 删除回测记录（带二次确认）
  const handleDelete = (resultId: string) => {
    Modal.confirm({
      title: '确认删除',
      icon: <ExclamationCircleOutlined />,
      content: `确定要删除回测记录 "${resultId}" 吗？此操作不可撤销。`,
      okText: '删除',
      okType: 'danger',
      cancelText: '取消',
      onOk: async () => {
        try {
          await deleteBacktestRecord(resultId)
          message.success('删除成功')
          loadHistory()
        } catch (err: any) {
          message.error(err.message)
        }
      },
    })
  }

  // Feature #72: 对比按钮点击
  const handleCompare = () => {
    if (selectedIds.length > 4) {
      message.warning('最多选择 4 个回测记录进行对比')
      return
    }
    if (selectedIds.length >= 2 && selectedIds.length <= 4) {
      navigate(`/backtest/compare?ids=${selectedIds.join(',')}`)
    }
  }

  // 提取唯一策略名列表（用于筛选 Select）
  const strategyOptions = Array.from(
    new Set(records.filter(r => !r.is_corrupted).map(r => r.strategy)),
  ).map(s => ({ value: s, label: s }))

  // Feature #58: Table 列定义
  const columns: ColumnsType<BacktestHistoryItem> = [
    {
      title: '策略',
      dataIndex: 'strategy',
      key: 'strategy',
      render: (text: string, record: BacktestHistoryItem) =>
        record.is_corrupted ? (
          <Tag data-testid="corrupted-tag" color="red">
            数据损坏
          </Tag>
        ) : (
          text
        ),
    },
    {
      title: '日期区间',
      key: 'period',
      render: (_: any, record: BacktestHistoryItem) =>
        record.is_corrupted ? '-' : `${record.start_date} ~ ${record.end_date}`,
    },
    {
      title: '收益率',
      dataIndex: 'total_return',
      key: 'total_return',
      render: (val: number | null) =>
        val !== null ? `${(val * 100).toFixed(2)}%` : '-',
    },
    {
      title: '最大回撤',
      dataIndex: 'max_drawdown',
      key: 'max_drawdown',
      render: (val: number | null) =>
        val !== null ? `${(val * 100).toFixed(2)}%` : '-',
    },
    {
      title: '执行时间',
      dataIndex: 'generated_at',
      key: 'generated_at',
      sorter: (a: BacktestHistoryItem, b: BacktestHistoryItem) =>
        a.generated_at.localeCompare(b.generated_at),
      defaultSortOrder: 'descend',
      render: (val: string) => (val ? new Date(val).toLocaleString() : '-'),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: BacktestHistoryItem) => (
        <Space>
          {!record.is_corrupted && (
            <Button
              data-testid={`view-result-${record.result_id}`}
              type="link"
              icon={<EyeOutlined />}
              onClick={() => navigate(`/backtest/result/${record.result_id}`)}
            >
              详情
            </Button>
          )}
          <Button
            data-testid={`delete-btn-${record.result_id}`}
            type="link"
            danger
            icon={<DeleteOutlined />}
            onClick={() => handleDelete(record.result_id)}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ]

  return (
    <div data-testid="backtest-history-list">
      {/* Feature #57: 策略筛选 + Feature #72: 对比按钮 */}
      <Space style={{ marginBottom: 16 }}>
        <span>策略筛选：</span>
        <Select
          data-testid="history-strategy-filter"
          allowClear
          placeholder="全部策略"
          style={{ width: 200 }}
          value={filterStrategy}
          onChange={setFilterStrategy}
          options={strategyOptions}
        />
        <Button
          data-testid="compare-btn"
          type="primary"
          icon={<BarChartOutlined />}
          disabled={selectedIds.length < 2}
          onClick={handleCompare}
        >
          对比分析 ({selectedIds.length})
        </Button>
      </Space>

      {/* Feature #60: 空列表提示 */}
      {!loading && records.length === 0 ? (
        <Empty
          data-testid="empty-history"
          description="暂无历史回测记录"
        />
      ) : (
        <Table
          rowKey="result_id"
          columns={columns}
          dataSource={records}
          loading={loading}
          pagination={false}
          size="small"
          rowSelection={{
            type: 'checkbox',
            selectedRowKeys: selectedIds,
            onChange: (keys) => setSelectedIds(keys),
            getCheckboxProps: (record) => ({
              disabled: record.is_corrupted,
              'data-testid': `compare-checkbox-${record.result_id}`,
            }),
          }}
          onRow={(record) => ({
            'data-testid': `history-row-${record.result_id}`,
          } as any)}
        />
      )}
    </div>
  )
}

export default BacktestHistoryList
