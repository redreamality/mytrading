// ABOUTME: 单个策略卡片组件，展示策略名称、描述、启用状态开关和参数编辑面板。
// Feature #75: 策略配置页面以卡片形式展示。
// Feature #77: 策略参数根据 schema 渲染为对应表单控件。
// Feature #78: 保存策略配置。

import { useState } from 'react'
import { Card, Switch, Tag, Typography, Button, message } from 'antd'
import { EditOutlined, UpOutlined } from '@ant-design/icons'
import type { StrategyConfigItem } from '../../types/strategy'
import { updateStrategy } from '../../api/strategy'
import StrategyParamEditor from './StrategyParamEditor'

interface StrategyCardProps {
  strategy: StrategyConfigItem
  /** 策略更新后的回调 */
  onUpdated?: () => void
}

/**
 * Feature #75/#77/#78: 策略卡片组件。
 * 展示策略基本信息、启用/禁用可操作开关、参数预览和参数编辑面板。
 */
function StrategyCard({ strategy, onUpdated }: StrategyCardProps) {
  const [enabled, setEnabled] = useState(strategy.enabled)
  const [switching, setSwitching] = useState(false)
  const [expanded, setExpanded] = useState(false)

  const handleSwitchChange = async (checked: boolean) => {
    setSwitching(true)
    try {
      await updateStrategy(strategy.name, { enabled: checked })
      setEnabled(checked)
      message.success(`策略 ${strategy.name} 已${checked ? '启用' : '禁用'}`)
      onUpdated?.()
    } catch (err: any) {
      message.error(err.message || '保存失败')
    } finally {
      setSwitching(false)
    }
  }

  // 参数预览：排除 dict 类型的嵌套参数
  const paramEntries = Object.entries(strategy.params).filter(
    ([, val]) => typeof val !== 'object' || val === null,
  )

  return (
    <Card
      data-testid={`strategy-card-${strategy.name}`}
      hoverable
      style={{ height: '100%' }}
    >
      <Card.Meta
        title={
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span>{strategy.name}</span>
            <Tag
              data-testid={`strategy-enabled-tag-${strategy.name}`}
              color={enabled ? 'green' : 'default'}
            >
              {enabled ? '已启用' : '已禁用'}
            </Tag>
          </div>
        }
        description={strategy.description}
      />

      <div style={{ marginTop: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
        <Typography.Text type="secondary">状态:</Typography.Text>
        <Switch
          data-testid={`strategy-switch-${strategy.name}`}
          checked={enabled}
          onChange={handleSwitchChange}
          loading={switching}
          size="small"
        />
      </div>

      <div
        data-testid={`strategy-params-${strategy.name}`}
        style={{ marginTop: 12 }}
      >
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          参数预览:
        </Typography.Text>
        <div style={{ fontSize: 12, color: '#666', marginTop: 4 }}>
          {paramEntries.length > 0
            ? paramEntries.map(([key, val]) => (
                <div key={key}>
                  {key} = {String(val)}
                </div>
              ))
            : '无参数'}
        </div>
      </div>

      <div style={{ marginTop: 12 }}>
        <Button
          data-testid={`edit-params-btn-${strategy.name}`}
          type="link"
          size="small"
          icon={expanded ? <UpOutlined /> : <EditOutlined />}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? '收起参数' : '编辑参数'}
        </Button>
      </div>

      {expanded && (
        <div
          data-testid={`param-editor-panel-${strategy.name}`}
          style={{ marginTop: 8, padding: 12, background: '#fafafa', borderRadius: 4 }}
        >
          <StrategyParamEditor
            strategyName={strategy.name}
            onSaved={onUpdated}
          />
        </div>
      )}
    </Card>
  )
}

export default StrategyCard
