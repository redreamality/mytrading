// ABOUTME: 策略配置页面，以卡片形式展示所有策略，支持编辑参数和启用/禁用操作。
// Feature #75: 策略配置页面以卡片形式展示。
// Feature #77: 策略参数根据 schema 渲染为对应表单控件。
// Feature #78: PUT /api/strategies/{name} 保存策略配置。
// Feature #81: 有任务运行时显示提示。

import { useState, useEffect, useCallback } from 'react'
import { Typography, Row, Col, Spin, message } from 'antd'
import type { StrategyConfigItem } from '../types/strategy'
import { fetchStrategies } from '../api/strategy'
import { fetchSyncStatus } from '../api/data'
import StrategyCard from '../components/strategy/StrategyCard'

/**
 * Feature #75/#77/#78: 策略配置页面。
 * 以卡片形式展示所有策略，支持编辑参数和启用/禁用操作，保存后自动刷新。
 */
function StrategyConfigPage() {
  const [strategies, setStrategies] = useState<StrategyConfigItem[]>([])
  const [loading, setLoading] = useState(true)
  const [isTaskRunning, setIsTaskRunning] = useState(false)

  const loadStrategies = useCallback(() => {
    fetchStrategies()
      .then(list => setStrategies(list))
      .catch(err => message.error(err.message))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    loadStrategies()
  }, [loadStrategies])

  // Feature #81: 检查是否有同步任务在运行
  useEffect(() => {
    fetchSyncStatus()
      .then(s => setIsTaskRunning(s.is_syncing))
      .catch(() => {/* 忽略错误 */})
  }, [])

  const handleStrategyUpdated = () => {
    // 保存成功后刷新策略列表
    loadStrategies()
  }

  return (
    <div data-testid="strategy-config-page">
      <Typography.Title level={3}>策略配置</Typography.Title>

      <Spin spinning={loading}>
        <Row gutter={[16, 16]}>
          {strategies.map(strategy => (
            <Col key={strategy.name} xs={24} sm={12} lg={8}>
              <StrategyCard
                strategy={strategy}
                onUpdated={handleStrategyUpdated}
                isTaskRunning={isTaskRunning}
              />
            </Col>
          ))}
        </Row>
      </Spin>
    </div>
  )
}

export default StrategyConfigPage
