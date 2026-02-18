// ABOUTME: 策略配置页面，以卡片形式展示所有策略，含启用/禁用开关状态展示。
// Feature #75: 策略配置页面以卡片形式展示。

import { useState, useEffect } from 'react'
import { Typography, Row, Col, Spin, message } from 'antd'
import type { StrategyConfigItem } from '../types/strategy'
import { fetchStrategies } from '../api/strategy'
import StrategyCard from '../components/strategy/StrategyCard'

function StrategyConfigPage() {
  const [strategies, setStrategies] = useState<StrategyConfigItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchStrategies()
      .then(list => setStrategies(list))
      .catch(err => message.error(err.message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div data-testid="strategy-config-page">
      <Typography.Title level={3}>策略配置</Typography.Title>

      <Spin spinning={loading}>
        <Row gutter={[16, 16]}>
          {strategies.map(strategy => (
            <Col key={strategy.name} xs={24} sm={12} lg={8}>
              <StrategyCard strategy={strategy} />
            </Col>
          ))}
        </Row>
      </Spin>
    </div>
  )
}

export default StrategyConfigPage
