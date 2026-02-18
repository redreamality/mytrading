// ABOUTME: 高级参数折叠面板组件，展示所选策略的参数 schema 并允许用户临时覆盖参数值。
// Features: #48(参数 schema 展示), #54(策略参数临时覆盖)

import { useState, useEffect, useCallback } from 'react'
import { Collapse, InputNumber, Switch, Spin, Row, Col, Typography } from 'antd'
import type { StrategyParamSchema, StrategySchemaResponse } from '../../types/backtest'
import { fetchStrategySchema } from '../../api/backtest'

interface AdvancedParamsPanelProps {
  strategyName: string | undefined
  onChange: (params: Record<string, any> | null) => void
}

/**
 * Feature #48: 高级参数折叠面板。
 * 展开后调用 GET /api/strategies/{name}/schema 加载参数定义，
 * 用户可修改参数值作为 strategy_params 临时覆盖。
 */
function AdvancedParamsPanel({ strategyName, onChange }: AdvancedParamsPanelProps) {
  const [schema, setSchema] = useState<StrategySchemaResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [paramValues, setParamValues] = useState<Record<string, any>>({})
  const [defaults, setDefaults] = useState<Record<string, any>>({})

  // 策略变更时重置
  useEffect(() => {
    setSchema(null)
    setParamValues({})
    setDefaults({})
    setError(null)
    onChange(null)
  }, [strategyName]) // eslint-disable-line react-hooks/exhaustive-deps

  // 面板展开时加载 schema
  const handleCollapseChange = useCallback((keys: string | string[]) => {
    const isOpen = Array.isArray(keys) ? keys.length > 0 : !!keys
    if (isOpen && strategyName && !schema && !loading) {
      setLoading(true)
      fetchStrategySchema(strategyName)
        .then(data => {
          setSchema(data)
          // 初始化默认值
          const defs: Record<string, any> = {}
          data.params.forEach(p => {
            defs[p.name] = p.default
          })
          setDefaults(defs)
          setParamValues(defs)
        })
        .catch(err => setError(err.message))
        .finally(() => setLoading(false))
    }
  }, [strategyName, schema, loading])

  // 参数变更处理
  const handleParamChange = (name: string, value: any) => {
    const newValues = { ...paramValues, [name]: value }
    setParamValues(newValues)

    // Feature #54: 只传递与默认值不同的参数
    const changed: Record<string, any> = {}
    let hasChanges = false
    for (const [key, val] of Object.entries(newValues)) {
      if (val !== defaults[key]) {
        changed[key] = val
        hasChanges = true
      }
    }
    onChange(hasChanges ? changed : null)
  }

  if (!strategyName) return null

  return (
    <div data-testid="advanced-params-panel">
      <Collapse onChange={handleCollapseChange}>
        <Collapse.Panel
          header={<span data-testid="advanced-params-header">高级参数</span>}
          key="advanced"
        >
          {loading && <Spin />}
          {error && <Typography.Text type="danger">{error}</Typography.Text>}
          {schema && (
            <Row gutter={[16, 16]}>
              {schema.params.map(param => (
                <Col span={8} key={param.name}>
                  <ParamControl
                    param={param}
                    value={paramValues[param.name]}
                    onChange={(val) => handleParamChange(param.name, val)}
                  />
                </Col>
              ))}
            </Row>
          )}
        </Collapse.Panel>
      </Collapse>
    </div>
  )
}

/** 根据参数类型渲染对应控件。 */
function ParamControl({
  param,
  value,
  onChange,
}: {
  param: StrategyParamSchema
  value: any
  onChange: (value: any) => void
}) {
  if (param.type === 'bool') {
    return (
      <div>
        <div style={{ marginBottom: 4 }}>{param.name}</div>
        <Switch
          data-testid={`param-${param.name}`}
          checked={value ?? param.default}
          onChange={onChange}
        />
        {param.description && (
          <div style={{ fontSize: 12, color: '#999' }}>{param.description}</div>
        )}
      </div>
    )
  }

  return (
    <div>
      <div style={{ marginBottom: 4 }}>{param.name}</div>
      <InputNumber
        data-testid={`param-${param.name}`}
        style={{ width: '100%' }}
        value={value ?? param.default}
        onChange={onChange}
        min={param.min ?? undefined}
        max={param.max ?? undefined}
        step={param.step ?? (param.type === 'int' ? 1 : 0.01)}
      />
      {param.description && (
        <div style={{ fontSize: 12, color: '#999' }}>{param.description}</div>
      )}
    </div>
  )
}

export default AdvancedParamsPanel
