// ABOUTME: 单个策略卡片组件，展示策略名称、描述、启用状态和参数预览。
// Feature #75: 策略配置页面以卡片形式展示。

import { Card, Switch, Tag, Typography, message } from 'antd'
import type { StrategyConfigItem } from '../../types/strategy'

interface StrategyCardProps {
  strategy: StrategyConfigItem
}

/**
 * Feature #75: 策略卡片组件。
 * 展示策略基本信息、启用/禁用开关状态和参数预览。
 * 注意：#75 只要求展示状态，开关保存功能（#78）本批不实现。
 */
function StrategyCard({ strategy }: StrategyCardProps) {
  const handleSwitchClick = () => {
    message.info('保存功能开发中')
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
              color={strategy.enabled ? 'green' : 'default'}
            >
              {strategy.enabled ? '已启用' : '已禁用'}
            </Tag>
          </div>
        }
        description={strategy.description}
      />

      <div style={{ marginTop: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
        <Typography.Text type="secondary">状态:</Typography.Text>
        <Switch
          data-testid={`strategy-switch-${strategy.name}`}
          checked={strategy.enabled}
          onClick={handleSwitchClick}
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
    </Card>
  )
}

export default StrategyCard
