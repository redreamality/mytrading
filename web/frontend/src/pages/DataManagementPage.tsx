// ABOUTME: 数据管理页面，展示各数据类型的统计信息和同步操作。
// Feature #83: 数据管理页面展示各数据类型的统计信息。
// Feature #84: data/ 目录不存在时所有状态显示「未初始化」而非报错。
// Feature #85: data_status.json 缓存不存在时触发后台扫描并生成缓存。
// Feature #86: POST /api/data/sync 触发全量数据同步。

import { useState, useEffect } from 'react'
import { Typography, Row, Col, Spin, Button, message } from 'antd'
import { SyncOutlined } from '@ant-design/icons'
import type { DataStatusResponse } from '../types/data'
import { fetchDataStatus, triggerDataSync, fetchSyncStatus } from '../api/data'
import DataTypeCard from '../components/data/DataTypeCard'

/** 数据类型中文名称映射。 */
const DATA_TYPE_NAMES: Record<string, string> = {
  kline: '日K线',
  weekly: '周K线',
  index: '指数数据',
  financial: '财务数据',
  sector: '板块数据',
  mktcap: '市值数据',
}

const DATA_TYPE_KEYS = ['kline', 'weekly', 'index', 'financial', 'sector', 'mktcap'] as const

/**
 * Feature #83/#84/#85/#86: 数据管理页面。
 * 展示六种数据类型的同步状态卡片，支持触发全量数据同步。
 */
function DataManagementPage() {
  const [dataStatus, setDataStatus] = useState<DataStatusResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = () => {
    setLoading(true)
    Promise.all([fetchDataStatus(), fetchSyncStatus()])
      .then(([status, syncStatus]) => {
        setDataStatus(status)
        setSyncing(syncStatus.is_syncing)
      })
      .catch(err => message.error(err.message))
      .finally(() => setLoading(false))
  }

  const handleSync = async () => {
    setSyncing(true)
    try {
      await triggerDataSync()
      message.success('数据同步已启动')
    } catch (err: any) {
      message.error(err.message || '触发同步失败')
      setSyncing(false)
    }
  }

  return (
    <div data-testid="data-management-page">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Typography.Title level={3} style={{ margin: 0 }}>数据管理</Typography.Title>
        <Button
          data-testid="start-sync-btn"
          type="primary"
          icon={<SyncOutlined spin={syncing} />}
          onClick={handleSync}
          disabled={syncing}
          loading={syncing}
        >
          {syncing ? '同步中...' : '开始同步'}
        </Button>
      </div>

      {dataStatus?.latest_trading_date && (
        <Typography.Paragraph type="secondary">
          最近交易日: {dataStatus.latest_trading_date}
        </Typography.Paragraph>
      )}

      <Spin spinning={loading}>
        <Row gutter={[16, 16]}>
          {DATA_TYPE_KEYS.map(key => {
            const item = dataStatus?.[key]
            return (
              <Col key={key} xs={24} sm={12} lg={8}>
                <DataTypeCard
                  name={DATA_TYPE_NAMES[key]}
                  typeName={key}
                  synced={item?.synced ?? false}
                  count={item?.count ?? 0}
                  latestDate={item?.latest_date ?? null}
                />
              </Col>
            )
          })}
        </Row>
      </Spin>
    </div>
  )
}

export default DataManagementPage
