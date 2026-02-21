// ABOUTME: 回测页面组件，包含策略选择、日期范围、参数配置、表单校验、任务提交、历史记录和任务状态持久化。
// Features: #44(策略下拉), #45(日期范围), #46(默认值), #47(参数校验), #48(高级参数),
//           #51(Spinner+计时器), #54(参数覆盖), #55(同步禁用), #56-61(回测历史),
//           #130(localStorage 持久化 task_id，刷新后恢复 SSE 连接)

import { useState, useEffect, useCallback } from 'react'
import {
  Typography,
  Card,
  Select,
  DatePicker,
  InputNumber,
  Button,
  Alert,
  Space,
  Row,
  Col,
  Spin,
  message,
} from 'antd'
import type { Dayjs } from 'dayjs'
import type { StrategyConfigItem, BacktestRunRequest, BacktestStatusEvent } from '../types/backtest'
import { fetchStrategiesConfig, submitBacktest, subscribeBacktestStatus } from '../api/backtest'
import { fetchSyncStatus } from '../api/data'
import AdvancedParamsPanel from '../components/backtest/AdvancedParamsPanel'
import BacktestHistoryList from '../components/backtest/BacktestHistoryList'

// Feature #130: localStorage 持久化 key
const BACKTEST_TASK_KEY = 'backtest_task_id'

// Feature #46: 默认参数值（与 BacktestConfig 一致）
const DEFAULT_INITIAL_CAPITAL = 100000
const DEFAULT_MAX_POSITIONS = 5
const DEFAULT_POSITION_SIZE = 0.2
const DEFAULT_HOLDING_DAYS = 5

// Feature #47: 校验错误信息
interface FormErrors {
  initialCapital: string | null
  positionSize: string | null
  holdingDays: string | null
  maxPositions: string | null
}

/**
 * 回测页面组件。
 *
 * 提供完整的回测任务提交流程：策略选择、日期范围、参数配置、表单校验。
 * 提交后通过 SSE 实时展示任务进度，并在 localStorage 持久化 task_id 以支持刷新恢复。
 * 底部展示回测历史记录列表，支持点击跳转详情页。
 */
function BacktestPage() {
  // 策略列表
  const [strategies, setStrategies] = useState<StrategyConfigItem[]>([])
  const [strategiesLoading, setStrategiesLoading] = useState(true)

  // Feature #44: 策略单选
  const [selectedStrategy, setSelectedStrategy] = useState<string | undefined>(undefined)

  // Feature #45: 日期范围
  const [startDate, setStartDate] = useState<Dayjs | null>(null)
  const [endDate, setEndDate] = useState<Dayjs | null>(null)

  // Feature #46: 回测参数（默认值）
  const [initialCapital, setInitialCapital] = useState<number | null>(DEFAULT_INITIAL_CAPITAL)
  const [maxPositions, setMaxPositions] = useState<number | null>(DEFAULT_MAX_POSITIONS)
  const [positionSize, setPositionSize] = useState<number | null>(DEFAULT_POSITION_SIZE)
  const [holdingDays, setHoldingDays] = useState<number | null>(DEFAULT_HOLDING_DAYS)
  const [stopLoss, setStopLoss] = useState<number | null>(null)
  const [takeProfit, setTakeProfit] = useState<number | null>(null)

  // Feature #47: 表单校验
  const [formErrors, setFormErrors] = useState<FormErrors>({
    initialCapital: null,
    positionSize: null,
    holdingDays: null,
    maxPositions: null,
  })

  // Feature #55: 同步状态
  const [isSyncing, setIsSyncing] = useState(false)

  // Feature #54: 策略参数临时覆盖
  const [strategyParams, setStrategyParams] = useState<Record<string, any> | null>(null)

  // 回测任务状态
  const [submitting, setSubmitting] = useState(false)
  const [taskStatus, setTaskStatus] = useState<BacktestStatusEvent | null>(null)

  // Feature #51: 前端计时器
  const [elapsedSeconds, setElapsedSeconds] = useState(0)

  // Feature #56: 回测完成后刷新历史列表
  const [refreshCounter, setRefreshCounter] = useState(0)

  useEffect(() => {
    if (!submitting) {
      setElapsedSeconds(0)
      return
    }
    const timer = setInterval(() => {
      setElapsedSeconds(prev => prev + 1)
    }, 1000)
    return () => clearInterval(timer)
  }, [submitting])

  // 加载策略列表
  useEffect(() => {
    fetchStrategiesConfig()
      .then(list => setStrategies(list))
      .catch(err => message.error(err.message))
      .finally(() => setStrategiesLoading(false))
  }, [])

  // Feature #55: 加载同步状态
  useEffect(() => {
    fetchSyncStatus()
      .then(status => setIsSyncing(status.is_syncing))
      .catch(() => {})
  }, [])

  // Feature #130: 页面加载时从 localStorage 恢复 task_id
  useEffect(() => {
    const savedTaskId = localStorage.getItem(BACKTEST_TASK_KEY)
    if (savedTaskId) {
      setSubmitting(true)
      subscribeBacktestStatus(savedTaskId, (event) => {
        setTaskStatus(event)
        if (event.status === 'completed') {
          message.success('回测完成')
          setSubmitting(false)
          localStorage.removeItem(BACKTEST_TASK_KEY)
          setRefreshCounter(prev => prev + 1)
        } else if (event.status === 'failed') {
          message.error(event.error || '回测失败')
          setSubmitting(false)
          localStorage.removeItem(BACKTEST_TASK_KEY)
        }
      })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Feature #47: 参数校验
  const validateForm = useCallback((): boolean => {
    const errors: FormErrors = {
      initialCapital: null,
      positionSize: null,
      holdingDays: null,
      maxPositions: null,
    }
    let valid = true

    if (initialCapital === null || initialCapital <= 0) {
      errors.initialCapital = '初始资金必须大于 0'
      valid = false
    }
    if (positionSize === null || positionSize <= 0 || positionSize > 1) {
      errors.positionSize = '仓位比例必须在 0 到 1 之间'
      valid = false
    }
    if (holdingDays === null || holdingDays < 1) {
      errors.holdingDays = '持仓天数必须大于等于 1'
      valid = false
    }
    if (maxPositions === null || maxPositions < 1) {
      errors.maxPositions = '最大持仓数必须大于等于 1'
      valid = false
    }

    setFormErrors(errors)
    return valid
  }, [initialCapital, positionSize, holdingDays, maxPositions])

  // 提交回测
  const handleSubmit = async () => {
    if (!validateForm()) return
    if (!selectedStrategy) {
      message.warning('请选择策略')
      return
    }
    if (!startDate || !endDate) {
      message.warning('请选择日期范围')
      return
    }

    setSubmitting(true)
    setTaskStatus(null)

    try {
      const request: BacktestRunRequest = {
        strategy: selectedStrategy,
        start_date: startDate.format('YYYY-MM-DD'),
        end_date: endDate.format('YYYY-MM-DD'),
        initial_capital: initialCapital!,
        max_positions: maxPositions!,
        position_size: positionSize!,
        holding_days: holdingDays!,
        stop_loss: stopLoss,
        take_profit: takeProfit,
        strategy_params: strategyParams,
      }

      const resp = await submitBacktest(request)
      message.success('回测任务已提交')

      // Feature #130: 保存 task_id 到 localStorage
      localStorage.setItem(BACKTEST_TASK_KEY, resp.task_id)

      // Feature #50: 订阅 SSE 状态推送
      subscribeBacktestStatus(resp.task_id, (event) => {
        setTaskStatus(event)
        if (event.status === 'completed') {
          message.success('回测完成')
          setSubmitting(false)
          localStorage.removeItem(BACKTEST_TASK_KEY)  // Feature #130: 清除
          setRefreshCounter(prev => prev + 1)
        } else if (event.status === 'failed') {
          message.error(event.error || '回测失败')
          setSubmitting(false)
          localStorage.removeItem(BACKTEST_TASK_KEY)  // Feature #130: 清除
        }
      })
    } catch (err: any) {
      message.error(err.message)
      setSubmitting(false)
    }
  }

  // Feature #45: 结束日期不能早于开始日期
  const disabledEndDate = (current: Dayjs) => {
    if (!startDate) return false
    return current.isBefore(startDate, 'day')
  }

  // 是否可以提交
  const canSubmit = !isSyncing && !submitting && !!selectedStrategy && !!startDate && !!endDate

  return (
    <div data-testid="backtest-page">
      <Typography.Title level={3}>回测</Typography.Title>

      {/* Feature #55: 同步禁用提示 */}
      {isSyncing && (
        <Alert
          data-testid="sync-disabled-tip"
          type="warning"
          showIcon
          message="数据同步中，请等待同步完成后再执行回测"
          style={{ marginBottom: 16 }}
        />
      )}

      <Space direction="vertical" size={16} style={{ width: '100%' }}>
        {/* Feature #44: 策略选择 */}
        <Card title="策略选择" size="small">
          <Spin spinning={strategiesLoading}>
            <Select
              data-testid="strategy-select"
              placeholder="请选择策略"
              style={{ width: '100%' }}
              value={selectedStrategy}
              onChange={setSelectedStrategy}
              options={strategies
                .filter(s => s.enabled)
                .map(s => ({
                  value: s.name,
                  label: `${s.name} - ${s.description}`,
                }))}
            />
          </Spin>
        </Card>

        {/* Feature #45: 日期范围选择 */}
        <Card title="日期范围" size="small">
          <Row gutter={16}>
            <Col span={12}>
              <div style={{ marginBottom: 4 }}>开始日期</div>
              <div data-testid="start-date">
                <DatePicker
                  style={{ width: '100%' }}
                  value={startDate}
                  onChange={setStartDate}
                  placeholder="选择开始日期"
                />
              </div>
            </Col>
            <Col span={12}>
              <div style={{ marginBottom: 4 }}>结束日期</div>
              <div data-testid="end-date">
                <DatePicker
                  style={{ width: '100%' }}
                  value={endDate}
                  onChange={setEndDate}
                  disabledDate={disabledEndDate}
                  placeholder="选择结束日期"
                />
              </div>
            </Col>
          </Row>
        </Card>

        {/* Feature #46/#47: 回测参数 */}
        <Card title="回测参数" size="small">
          <Row gutter={[16, 16]}>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>初始资金</div>
              <div data-testid="initial-capital-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={initialCapital}
                  onChange={setInitialCapital}
                  min={0}
                  step={10000}
                  status={formErrors.initialCapital ? 'error' : undefined}
                />
              </div>
              {formErrors.initialCapital && (
                <div data-testid="form-error-initial-capital" style={{ color: '#ff4d4f', fontSize: 12 }}>
                  {formErrors.initialCapital}
                </div>
              )}
            </Col>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>最大持仓数</div>
              <div data-testid="max-positions-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={maxPositions}
                  onChange={setMaxPositions}
                  min={1}
                  step={1}
                  status={formErrors.maxPositions ? 'error' : undefined}
                />
              </div>
            </Col>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>仓位比例</div>
              <div data-testid="position-size-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={positionSize}
                  onChange={setPositionSize}
                  min={0}
                  max={1}
                  step={0.1}
                  status={formErrors.positionSize ? 'error' : undefined}
                />
              </div>
              {formErrors.positionSize && (
                <div data-testid="form-error-position-size" style={{ color: '#ff4d4f', fontSize: 12 }}>
                  {formErrors.positionSize}
                </div>
              )}
            </Col>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>持仓天数</div>
              <div data-testid="holding-days-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={holdingDays}
                  onChange={setHoldingDays}
                  min={1}
                  step={1}
                  status={formErrors.holdingDays ? 'error' : undefined}
                />
              </div>
              {formErrors.holdingDays && (
                <div data-testid="form-error-holding-days" style={{ color: '#ff4d4f', fontSize: 12 }}>
                  {formErrors.holdingDays}
                </div>
              )}
            </Col>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>止损比例</div>
              <div data-testid="stop-loss-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={stopLoss}
                  onChange={setStopLoss}
                  min={0}
                  max={1}
                  step={0.05}
                  placeholder="不设置"
                />
              </div>
            </Col>
            <Col span={8}>
              <div style={{ marginBottom: 4 }}>止盈比例</div>
              <div data-testid="take-profit-input">
                <InputNumber
                  style={{ width: '100%' }}
                  value={takeProfit}
                  onChange={setTakeProfit}
                  min={0}
                  max={10}
                  step={0.05}
                  placeholder="不设置"
                />
              </div>
            </Col>
          </Row>
        </Card>

        {/* Feature #48: 高级参数折叠面板 */}
        <AdvancedParamsPanel
          strategyName={selectedStrategy}
          onChange={setStrategyParams}
        />

        {/* 提交按钮和任务状态 */}
        <Card size="small">
          <Space direction="vertical" style={{ width: '100%' }}>
            <Button
              data-testid="run-backtest-btn"
              type="primary"
              size="large"
              block
              loading={submitting}
              disabled={!canSubmit}
              onClick={handleSubmit}
            >
              开始回测
            </Button>

            {/* Feature #51: 回测任务进度 */}
            {submitting && (
              <BacktestProgress
                status={taskStatus}
                submitting={submitting}
                elapsedSeconds={elapsedSeconds}
              />
            )}
            {!submitting && taskStatus && (
              <BacktestProgress
                status={taskStatus}
                submitting={false}
                elapsedSeconds={elapsedSeconds}
              />
            )}
          </Space>
        </Card>

        {/* Feature #56-61: 回测历史记录 */}
        <Card title="历史记录" size="small">
          <BacktestHistoryList refreshTrigger={refreshCounter} />
        </Card>
      </Space>
    </div>
  )
}

/** 格式化秒数为 mm:ss 格式。 */
function formatTimer(seconds: number): string {
  const m = Math.floor(seconds / 60).toString().padStart(2, '0')
  const s = (seconds % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

/**
 * Feature #51: 回测进度展示组件（增强版）。
 * running 状态显示 Spinner + 计时器，completed/failed 显示结果。
 */
function BacktestProgress({
  status,
  submitting,
  elapsedSeconds,
}: {
  status: BacktestStatusEvent | null
  submitting: boolean
  elapsedSeconds: number
}) {
  // completed
  if (status?.status === 'completed') {
    return (
      <Alert
        type="success"
        showIcon
        message="回测完成"
        description={
          <Space direction="vertical">
            <span>{`耗时 ${status.elapsed_seconds.toFixed(1)} 秒`}</span>
            {status.result_id && (
              <span data-testid="backtest-result-link">
                结果 ID: {status.result_id}
              </span>
            )}
          </Space>
        }
      />
    )
  }

  // failed
  if (status?.status === 'failed') {
    return (
      <Alert
        type="error"
        showIcon
        message="回测失败"
        description={status.error || '未知错误'}
      />
    )
  }

  // running / pending
  if (submitting) {
    return (
      <div style={{ textAlign: 'center', padding: '16px 0' }}>
        <Space direction="vertical" align="center">
          <Spin data-testid="backtest-spinner" size="large" />
          <span data-testid="backtest-timer" style={{ fontSize: 16, fontWeight: 'bold' }}>
            {formatTimer(elapsedSeconds)}
          </span>
          <span>{status?.progress || '回测运行中...'}</span>
        </Space>
      </div>
    )
  }

  return null
}

export default BacktestPage
