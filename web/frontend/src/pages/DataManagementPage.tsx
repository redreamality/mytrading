// ABOUTME: 数据管理页面，展示各数据类型的统计信息和同步操作。
// Feature #83: 数据管理页面展示各数据类型的统计信息。
// Feature #84: data/ 目录不存在时所有状态显示「未初始化」而非报错。
// Feature #85: data_status.json 缓存不存在时触发后台扫描并生成缓存。
// Feature #86: POST /api/data/sync 触发全量数据同步。
// Feature #87: 同步进度显示（当前阶段 + 已耗时）。
// Feature #88: 同步完成后自动刷新数据状态卡片。
// Feature #90: 同步期间不阻塞 UI。
// Feature #91: 同步失败显示错误信息。
// Feature #92: 关闭页面重新打开后恢复同步状态。

import { useState, useEffect, useRef } from 'react'
import { Typography, Row, Col, Spin, Button, Alert, Progress, message } from 'antd'
import { SyncOutlined } from '@ant-design/icons'
import type { DataStatusResponse } from '../types/data'
import { fetchDataStatus, triggerDataSync, fetchSyncStatus } from '../api/data'
import type { SyncStatusResponse } from '../api/data'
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

/** Feature #87: 格式化耗时秒数为 mm:ss 格式。 */
function formatElapsed(seconds: number | undefined): string {
  if (!seconds) return '0:00'
  const m = Math.floor(seconds / 60)
  const s = Math.floor(seconds % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

/**
 * Feature #83-92: 数据管理页面。
 * 展示六种数据类型的同步状态卡片，支持触发全量数据同步，
 * 实时显示进度、自动刷新、错误显示、状态恢复。
 */
function DataManagementPage() {
  const [dataStatus, setDataStatus] = useState<DataStatusResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  // Feature #87: 详细同步状态
  const [syncStatus, setSyncStatus] = useState<SyncStatusResponse | null>(null)
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    loadData()
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current)
    }
  }, [])

  const loadData = () => {
    setLoading(true)
    Promise.all([fetchDataStatus(), fetchSyncStatus()])
      .then(([status, syncResp]) => {
        setDataStatus(status)
        setSyncStatus(syncResp)
        // Feature #92: 初始化时检测到同步中则恢复轮询
        if (syncResp.is_syncing) {
          setSyncing(true)
          startPolling()
        }
      })
      .catch(err => message.error(err.message))
      .finally(() => setLoading(false))
  }

  // Feature #87/#88: 同步期间轮询进度
  const startPolling = () => {
    if (pollingRef.current) clearInterval(pollingRef.current)
    pollingRef.current = setInterval(async () => {
      try {
        const status = await fetchSyncStatus()
        setSyncStatus(status)
        if (!status.is_syncing) {
          setSyncing(false)
          if (pollingRef.current) {
            clearInterval(pollingRef.current)
            pollingRef.current = null
          }
          // Feature #88: 自动刷新数据状态
          loadDataOnly()
          if (status.error) {
            message.error(status.failed_reason || '同步失败')
          } else {
            message.success('数据同步完成')
          }
        }
      } catch {
        // 轮询失败时静默处理
      }
    }, 2000)
  }

  /** 只刷新数据状态（不重置同步状态）。 */
  const loadDataOnly = () => {
    fetchDataStatus()
      .then(status => setDataStatus(status))
      .catch(() => {})
  }

  const handleSync = async () => {
    setSyncing(true)
    setSyncStatus(null)
    try {
      await triggerDataSync()
      message.success('数据同步已启动')
      startPolling()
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

      {/* Feature #87: 同步进度显示 */}
      {syncing && (
        <div data-testid="sync-progress" style={{ marginBottom: 16 }}>
          <Progress percent={99} status="active" showInfo={false} />
          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4 }}>
            <span data-testid="sync-stage">{syncStatus?.stage || '初始化...'}</span>
            <span data-testid="sync-elapsed">{formatElapsed(syncStatus?.elapsed_seconds)}</span>
          </div>
        </div>
      )}

      {/* Feature #91: 同步失败错误显示 */}
      {syncStatus?.error && !syncing && (
        <Alert
          data-testid="sync-error-alert"
          type="error"
          message="同步失败"
          description={syncStatus.failed_reason || syncStatus.error}
          showIcon
          closable
          style={{ marginBottom: 16 }}
        />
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
