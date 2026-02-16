import { useState, useEffect, useRef, useCallback } from 'react'
import {
  Typography, Card, Checkbox, Select, Button, Space, Row, Col,
  Alert, Spin, message, DatePicker,
} from 'antd'
import dayjs from 'dayjs'
import type { StrategyOption, SelectionRunResponse } from '../types/selection'
import { fetchStrategies, runSelection } from '../api/selection'
import { fetchDashboardOverview } from '../api/dashboard'

function SelectionPage() {
  // 策略列表
  const [strategies, setStrategies] = useState<StrategyOption[]>([])
  const [selectedStrategies, setSelectedStrategies] = useState<string[]>([])
  const [strategiesLoading, setStrategiesLoading] = useState(true)

  // 参数
  const [adjust, setAdjust] = useState<string>('qfq')
  const [date, setDate] = useState<string>('')
  const [dateLoading, setDateLoading] = useState(true)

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
  useEffect(() => {
    fetchDashboardOverview()
      .then(overview => {
        if (overview.latest_trading_date) {
          setDate(overview.latest_trading_date)
        } else {
          setDate('today')
        }
      })
      .catch(() => setDate('today'))
      .finally(() => setDateLoading(false))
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

  // Feature #23: 未选中任何策略时按钮 disabled
  const isRunDisabled = selectedStrategies.length === 0 || loading

  return (
    <div data-testid="selection-page">
      <Typography.Title level={3}>选股</Typography.Title>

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

      {/* 结果展示 */}
      {results && (
        <Card title="选股结果" data-testid="selection-results">
          {results.results.map(r => (
            <Card
              key={r.strategy}
              type="inner"
              title={`${r.strategy} — ${r.date}`}
              extra={`耗时 ${r.elapsed_seconds}s`}
              style={{ marginBottom: 8 }}
              data-testid={`result-card-${r.strategy}`}
            >
              <Typography.Text>
                从 {r.total_stocks} 只股票中选出 {r.stocks.length} 只
              </Typography.Text>
              {r.stocks.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  {r.stocks.map(s => (
                    <Typography.Text key={s.code} code style={{ marginRight: 8 }}>
                      {s.code}
                    </Typography.Text>
                  ))}
                </div>
              )}
            </Card>
          ))}
        </Card>
      )}
    </div>
  )
}

export default SelectionPage
