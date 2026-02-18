// ABOUTME: 策略参数编辑器组件，根据 schema 渲染表单控件并支持保存。
// Feature #77: 策略参数根据 schema 渲染为对应表单控件。
// Feature #78: 保存策略配置。
// Feature #79: 参数超出 schema 范围时表单校验红色提示。

import { useState, useEffect } from 'react'
import { InputNumber, Switch, Button, Spin, Typography, Row, Col, message } from 'antd'
import type { StrategyParamSchema, StrategySchemaResponse } from '../../types/strategy'
import { fetchStrategySchema, updateStrategy } from '../../api/strategy'

interface StrategyParamEditorProps {
  /** 策略名称 */
  strategyName: string
  /** 保存成功后的回调 */
  onSaved?: () => void
}

/**
 * Feature #77: 策略参数 schema 编辑器。
 * 加载策略参数 schema，根据类型渲染控件，支持编辑和保存。
 */
function StrategyParamEditor({ strategyName, onSaved }: StrategyParamEditorProps) {
  const [schema, setSchema] = useState<StrategySchemaResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [paramValues, setParamValues] = useState<Record<string, any>>({})
  const [defaults, setDefaults] = useState<Record<string, any>>({})

  useEffect(() => {
    setLoading(true)
    setError(null)
    fetchStrategySchema(strategyName)
      .then(data => {
        setSchema(data)
        const defs: Record<string, any> = {}
        data.params.forEach(p => {
          defs[p.name] = p.default
        })
        setDefaults(defs)
        setParamValues(defs)
      })
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [strategyName])

  const handleParamChange = (name: string, value: any) => {
    setParamValues(prev => ({ ...prev, [name]: value }))
  }

  // 计算是否有变更
  const isDirty = Object.keys(paramValues).some(key => paramValues[key] !== defaults[key])

  // Feature #79: 检查是否有任何参数校验失败
  const hasValidationErrors = schema
    ? schema.params.some(p => validateParam(paramValues[p.name], p) !== null)
    : false

  const handleSave = async () => {
    // 只保存变更的参数
    const changedParams: Record<string, any> = {}
    for (const [key, val] of Object.entries(paramValues)) {
      if (val !== defaults[key]) {
        changedParams[key] = val
      }
    }
    if (Object.keys(changedParams).length === 0) return

    setSaving(true)
    try {
      await updateStrategy(strategyName, { params: changedParams })
      message.success('参数保存成功')
      // 更新 defaults 为新值
      setDefaults({ ...paramValues })
      onSaved?.()
    } catch (err: any) {
      message.error(err.message || '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const handleReset = () => {
    setParamValues({ ...defaults })
  }

  if (loading) return <Spin size="small" />
  if (error) return <Typography.Text type="danger">{error}</Typography.Text>
  if (!schema || schema.params.length === 0) {
    return <Typography.Text type="secondary">无可编辑参数</Typography.Text>
  }

  return (
    <div data-testid={`param-editor-${strategyName}`}>
      <Row gutter={[16, 12]}>
        {schema.params.map(param => (
          <Col span={12} key={param.name}>
            <ParamControl
              param={param}
              value={paramValues[param.name]}
              onChange={(val) => handleParamChange(param.name, val)}
            />
          </Col>
        ))}
      </Row>
      <div style={{ marginTop: 12, display: 'flex', gap: 8 }}>
        <Button
          data-testid={`save-params-${strategyName}`}
          type="primary"
          size="small"
          disabled={!isDirty || hasValidationErrors}
          loading={saving}
          onClick={handleSave}
        >
          保存参数
        </Button>
        <Button
          data-testid={`reset-params-${strategyName}`}
          size="small"
          disabled={!isDirty}
          onClick={handleReset}
        >
          重置
        </Button>
      </div>
    </div>
  )
}

/**
 * Feature #79: 校验参数值是否在 schema 定义的范围内。
 * 超出范围时返回错误提示字符串，否则返回 null。
 */
function validateParam(value: any, param: StrategyParamSchema): string | null {
  if (value === null || value === undefined) return null
  if (param.type === 'int' || param.type === 'float') {
    if (param.min !== null && param.min !== undefined && value < param.min) {
      return `不能小于 ${param.min}`
    }
    if (param.max !== null && param.max !== undefined && value > param.max) {
      return `不能大于 ${param.max}`
    }
  }
  return null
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
      <div data-testid={`param-field-${param.name}`}>
        <div style={{ marginBottom: 4, fontSize: 13 }}>{param.name}</div>
        <Switch
          data-testid={`param-input-${param.name}`}
          checked={value ?? param.default}
          onChange={onChange}
          size="small"
        />
        {param.description && (
          <div style={{ fontSize: 11, color: '#999' }}>{param.description}</div>
        )}
      </div>
    )
  }

  // Feature #79: 校验并显示错误提示
  const errorMsg = validateParam(value, param)

  return (
    <div data-testid={`param-field-${param.name}`}>
      <div style={{ marginBottom: 4, fontSize: 13 }}>{param.name}</div>
      <InputNumber
        data-testid={`param-input-${param.name}`}
        style={{ width: '100%' }}
        size="small"
        status={errorMsg ? 'error' : undefined}
        value={value ?? param.default}
        onChange={onChange}
        step={param.step ?? (param.type === 'int' ? 1 : 0.01)}
      />
      {errorMsg && (
        <Typography.Text
          data-testid={`param-error-${param.name}`}
          type="danger"
          style={{ fontSize: 11, display: 'block', marginTop: 2 }}
        >
          {errorMsg}
        </Typography.Text>
      )}
      {!errorMsg && param.description && (
        <div style={{ fontSize: 11, color: '#999' }}>{param.description}</div>
      )}
    </div>
  )
}

export default StrategyParamEditor
