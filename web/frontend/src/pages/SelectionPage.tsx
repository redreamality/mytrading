import { useState, useEffect, useRef, useCallback, useMemo } from 'react'
import {
  Typography, Card, Checkbox, Select, Button, Space, Row, Col,
  Alert, Spin, message, DatePicker, Badge, Table,
} from 'antd'
import type { ColumnsType } from 'antd/es/table'
import dayjs from 'dayjs'
import type { StrategyOption, SelectionRunResponse, StockPick } from '../types/selection'
import { fetchStrategies, runSelection } from '../api/selection'
import { fetchDashboardOverview } from '../api/dashboard'
import { fetchSyncStatus } from '../api/data'
import { useNavigate } from 'react-router-dom'
import StockKlinePanel from '../components/selection/StockKlinePanel'

function SelectionPage() {
  // 策略列表
  const [strategies, setStrategies] = useState<StrategyOption[]>([])
  const [selectedStrategies, setSelectedStrategies] = useState<string[]>([])
  const [strategiesLoading, setStrategiesLoading] = useState(true)

  // 参数
  const [adjust, setAdjust] = useState<string>('qfq')
  const [date, setDate] = useState<string>('')
  const [dateLoading, setDateLoading] = useState(true)

  // Feature #30: 数据状态
  const [hasData, setHasData] = useState<boolean | null>(null) // null=加载中
  const navigate = useNavigate()

  // Feature #31: 同步状态
  const [isSyncing, setIsSyncing] = useState(false)
  const [syncMessage, setSyncMessage] = useState('')

  // 执行状态
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<SelectionRunResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Feature #25: spinner + 计时器
  const [elapsedSeconds, setElapsedSeconds] = useState(0)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const startTimer = useCallback(() => {
    setElapsedSeconds(0)
    timerRef.current = setInterval(() => {
      setElapsedSeconds(prev => prev + 1)
    }, 1000)
  }, [])

  const stopTimer = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current)
      timerRef.current = null
    }
  }, [])

  // 加载策略列表
  useEffect(() => {
    fetchStrategies()
      .then(list => {
        setStrategies(list)
        // Feature #20: 默认选中 enabled=true 的策略
        setSelectedStrategies(list.filter(s => s.enabled).map(s => s.name))
      })
      .catch(err => setError(err.message))
      .finally(() => setStrategiesLoading(false))
  }, [])

  // Feature #21: 加载最近交易日作为日期默认值
  // Feature #30: 检查是否有已同步数据
  useEffect(() => {
    fetchDashboardOverview()
      .then(overview => {
        if (overview.latest_trading_date) {
          setDate(overview.latest_trading_date)
        } else {
          setDate('today')
        }
        // Feature #30: 检查是否有已同步数据
        const anySynced = Object.values(overview.data_status).some(
          (s: any) => s.synced
        )
        setHasData(anySynced)
      })
      .catch(() => {
        setDate('today')
        setHasData(false) // 获取失败视为无数据
      })
      .finally(() => setDateLoading(false))
  }, [])

  // Feature #31: 加载同步状态
  useEffect(() => {
    fetchSyncStatus()
      .then(status => {
        setIsSyncing(status.is_syncing)
        setSyncMessage(status.message)
      })
      .catch(() => {
        // 忽略错误，默认不是同步中
      })
  }, [])

  // Feature #25: timer cleanup
  useEffect(() => {
    return () => stopTimer()
  }, [stopTimer])

  // 策略勾选变更
  const handleStrategyChange = (name: string, checked: boolean) => {
    setSelectedStrategies(prev =>
      checked ? [...prev, name] : prev.filter(n => n !== name)
    )
  }

  // 执行选股
  const handleRunSelection = async () => {
    setLoading(true)
    setError(null)
    setResults(null)
    startTimer()
    try {
      const resp = await runSelection({
        strategies: selectedStrategies,
        date,
        adjust,
      })
      setResults(resp)
      // Feature #29: 非交易日回退 Toast 提示
      if (resp.date_adjusted && resp.original_date && resp.adjusted_date) {
        message.info(`日期 ${resp.original_date} 为非交易日，已自动调整为 ${resp.adjusted_date}`)
      }
      message.success('选股完成！')
    } catch (err: any) {
      setError(err.message)
      message.error('选股执行失败')
    } finally {
      stopTimer()
      setLoading(false)
    }
  }

  // Feature #23 + #31: 按钮禁用条件扩展
  const isRunDisabled = selectedStrategies.length === 0 || loading || isSyncing

  return (
    <div data-testid="selection-page">
      <Typography.Title level={3}>选股</Typography.Title>

      {/* Feature #30: 无数据时显示提示 */}
      {hasData === false && (
        <Alert
          message="请先在数据管理页面同步数据"
          description={
            <span>
              选股功能需要市场数据支持。请先
              <a onClick={() => navigate('/data-management')}>前往数据管理页面</a>
              同步最新的 A 股数据。
            </span>
          }
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          data-testid="no-data-alert"
        />
      )}

      {/* Feature #31: 同步进行中提示 */}
      {isSyncing && (
        <Alert
          message={syncMessage || '数据同步中，请等待同步完成后再执行选股'}
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          data-testid="sync-in-progress-alert"
        />
      )}

      {/* Feature #20: 策略多选列表 */}
      <Card
        title="策略选择"
        style={{ marginBottom: 16 }}
        data-testid="strategy-selector"
      >
        {strategiesLoading ? (
          <Spin />
        ) : (
          <Space direction="vertical" style={{ width: '100%' }}>
            {strategies.map(s => (
              <Checkbox
                key={s.name}
                checked={selectedStrategies.includes(s.name)}
                onChange={e => handleStrategyChange(s.name, e.target.checked)}
                data-testid={`strategy-checkbox-${s.name}`}
              >
                <strong>{s.name}</strong>
                <Typography.Text type="secondary" style={{ marginLeft: 8 }}>
                  {s.description}
                </Typography.Text>
              </Checkbox>
            ))}
          </Space>
        )}
      </Card>

      {/* Feature #22: 复权方式下拉框 + Feature #21: 日期选择器 */}
      <Card title="参数设置" style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={12}>
            <Typography.Text>复权方式</Typography.Text>
            <Select
              value={adjust}
              onChange={setAdjust}
              style={{ width: '100%', marginTop: 8 }}
              data-testid="adjust-select"
              options={[
                { value: 'qfq', label: '前复权' },
                { value: 'hfq', label: '后复权' },
                { value: 'none', label: '不复权' },
              ]}
            />
          </Col>
          <Col span={12}>
            <Typography.Text>选股日期</Typography.Text>
            <div data-testid="date-picker" style={{ marginTop: 8 }}>
              {dateLoading ? (
                <Spin size="small" />
              ) : (
                <DatePicker
                  value={date && date !== 'today' ? dayjs(date) : undefined}
                  onChange={(d) => setDate(d ? d.format('YYYY-MM-DD') : 'today')}
                  style={{ width: '100%' }}
                  placeholder="选择日期"
                  allowClear={false}
                />
              )}
            </div>
          </Col>
        </Row>
      </Card>

      {/* Feature #23: 按钮禁用状态 */}
      <Button
        type="primary"
        size="large"
        onClick={handleRunSelection}
        disabled={isRunDisabled}
        loading={loading}
        data-testid="run-selection-button"
        style={{ marginBottom: 16 }}
      >
        开始选股
      </Button>

      {/* Feature #25: spinner + 计时器 */}
      {loading && (
        <Card data-testid="selection-loading" style={{ marginBottom: 16, textAlign: 'center' }}>
          <Spin size="large" />
          <div style={{ marginTop: 12 }}>
            <Typography.Text data-testid="elapsed-timer">
              已耗时 {elapsedSeconds} 秒
            </Typography.Text>
          </div>
        </Card>
      )}

      {/* 错误提示 */}
      {error && (
        <Alert
          message="选股失败"
          description={error}
          type="error"
          closable
          style={{ marginBottom: 16 }}
          data-testid="selection-error"
        />
      )}

      {/* Feature #34/#35/#40: 结果展示 */}
      {results && <SelectionResults results={results} />}
    </div>
  )
}

// ---------------------------------------------------------------
// Feature #35: 股票信息表格列定义
// ---------------------------------------------------------------
const stockColumns: ColumnsType<StockPick> = [
  {
    title: '代码',
    dataIndex: 'code',
    key: 'code',
    render: (code: string) => (
      <span data-testid="stock-code">{code}</span>
    ),
  },
  {
    title: '名称',
    dataIndex: 'name',
    key: 'name',
    render: (name: string) => (
      <span data-testid="stock-name">{name || '—'}</span>
    ),
  },
  {
    title: '收盘价',
    dataIndex: 'close',
    key: 'close',
    render: (close: number | null) => (
      <span data-testid="stock-close">
        {close != null ? close.toFixed(2) : '—'}
      </span>
    ),
  },
  {
    title: '涨跌幅',
    dataIndex: 'change_pct',
    key: 'change_pct',
    render: (pct: number | null) => {
      if (pct == null) return <span data-testid="stock-change">—</span>
      const color = pct > 0 ? 'red' : pct < 0 ? 'green' : undefined
      return (
        <span data-testid="stock-change" style={{ color }}>
          {pct > 0 ? '+' : ''}{pct.toFixed(2)}%
        </span>
      )
    },
  },
]

// ---------------------------------------------------------------
// Feature #34/#40: 选股结果展示子组件
// ---------------------------------------------------------------
function SelectionResults({ results }: { results: SelectionRunResponse }) {
  // Feature #40: 检查是否所有策略都无选出股票
  const totalSelected = useMemo(
    () => results.results.reduce((sum, r) => sum + r.stocks.length, 0),
    [results],
  )

  // Feature #36: 展开行状态管理
  const [expandedRows, setExpandedRows] = useState<Record<string, string[]>>({})

  const handleRowExpand = (strategy: string, code: string) => {
    setExpandedRows(prev => {
      const current = prev[strategy] || []
      const isExpanded = current.includes(code)
      return {
        ...prev,
        [strategy]: isExpanded
          ? current.filter(c => c !== code)
          : [...current, code],
      }
    })
  }

  if (totalSelected === 0) {
    return (
      <Alert
        message="今日无选股信号"
        type="info"
        showIcon
        data-testid="no-signal-message"
        style={{ marginBottom: 16 }}
      />
    )
  }

  return (
    <Card
      title="选股结果"
      data-testid="selection-results"
      extra={
        <Typography.Text type="secondary">
          共 {results.results.length} 个策略，选出 {totalSelected} 只股票
        </Typography.Text>
      }
    >
      {results.results.map(r => (
        <Card
          key={r.strategy}
          type="inner"
          title={
            <span>
              <span data-testid={`result-strategy-name-${r.strategy}`}>
                {r.strategy}
              </span>
              {' '}
              <Badge
                count={r.stocks.length}
                showZero
                style={{ backgroundColor: r.stocks.length > 0 ? '#1890ff' : '#d9d9d9' }}
                data-testid={`result-stock-count-${r.strategy}`}
              />
            </span>
          }
          extra={`${r.date} · 耗时 ${r.elapsed_seconds}s · 从 ${r.total_stocks} 只中选出`}
          style={{ marginBottom: 8 }}
          data-testid={`result-card-${r.strategy}`}
        >
          {r.stocks.length > 0 ? (
            <Table<StockPick>
              columns={stockColumns}
              dataSource={r.stocks}
              rowKey="code"
              pagination={false}
              size="small"
              expandable={{
                expandedRowKeys: expandedRows[r.strategy] || [],
                onExpand: (_expanded, record) => handleRowExpand(r.strategy, record.code),
                expandedRowRender: (record) => (
                  <StockKlinePanel
                    code={record.code}
                    strategy={r.strategy}
                    visible={true}
                  />
                ),
              }}
              onRow={(record) => ({
                onClick: () => handleRowExpand(r.strategy, record.code),
                style: { cursor: 'pointer' },
                'data-testid': `stock-row-${record.code}`,
              })}
            />
          ) : (
            <Typography.Text type="secondary">该策略未选出股票</Typography.Text>
          )}
        </Card>
      ))}
    </Card>
  )
}

export default SelectionPage
