import { useState, useEffect } from 'react'
import {
  Typography, Card, Checkbox, Select, Button, Space, Row, Col,
  Alert, Spin, message,
} from 'antd'
import type { StrategyOption, SelectionRunResponse } from '../types/selection'
import { fetchStrategies, runSelection } from '../api/selection'

function SelectionPage() {
  // 策略列表
  const [strategies, setStrategies] = useState<StrategyOption[]>([])
  const [selectedStrategies, setSelectedStrategies] = useState<string[]>([])
  const [strategiesLoading, setStrategiesLoading] = useState(true)

  // 参数
  const [adjust, setAdjust] = useState<string>('qfq')
  const [date] = useState<string>('today')

  // 执行状态
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<SelectionRunResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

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
    try {
      const resp = await runSelection({
        strategies: selectedStrategies,
        date,
        adjust,
      })
      setResults(resp)
      message.success('选股完成！')
    } catch (err: any) {
      setError(err.message)
      message.error('选股执行失败')
    } finally {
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

      {/* Feature #22: 复权方式下拉框 */}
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
