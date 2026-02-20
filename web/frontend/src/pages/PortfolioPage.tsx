// ABOUTME: 持仓管理主页面，包含实盘/模拟切换、持仓概览/历史交易/持仓分析三个子 Tab，以及买入/卖出浮动按钮。
// Feature #119: 前端 PortfolioPage 路由 + Tab 切换（实盘/模拟）

import { useState, useEffect, useCallback } from 'react'
import { Tabs, Segmented, Row, Col, FloatButton, message, Spin } from 'antd'
import { PlusOutlined, MinusOutlined } from '@ant-design/icons'

import type {
  PortfolioMode,
  HoldingRecord,
  ClosedTradeRecord,
  PortfolioAnalysis,
  BuyRequest,
  SellRequest,
} from '../types/portfolio'
import {
  fetchHoldings,
  fetchTrades,
  fetchAnalysis,
  recordBuy,
  recordSell,
  deleteHolding,
} from '../api/portfolio'

import PortfolioSummaryCards from '../components/portfolio/PortfolioSummaryCards'
import HoldingsTable from '../components/portfolio/HoldingsTable'
import TradeHistoryTable from '../components/portfolio/TradeHistoryTable'
import PositionPieChart from '../components/portfolio/PositionPieChart'
import IndustryPieChart from '../components/portfolio/IndustryPieChart'
import PortfolioEquityCurve from '../components/portfolio/PortfolioEquityCurve'
import PortfolioDrawdown from '../components/portfolio/PortfolioDrawdown'
import PortfolioMonthlyHeatmap from '../components/portfolio/PortfolioMonthlyHeatmap'
import BuyModal from '../components/portfolio/BuyModal'
import SellModal from '../components/portfolio/SellModal'

function PortfolioPage() {
  const [mode, setMode] = useState<PortfolioMode>('live')
  const [activeTab, setActiveTab] = useState('overview')
  const [buyModalVisible, setBuyModalVisible] = useState(false)
  const [sellModalVisible, setSellModalVisible] = useState(false)
  const [sellDefaultCode, setSellDefaultCode] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [actionLoading, setActionLoading] = useState(false)

  // 数据状态
  const [holdings, setHoldings] = useState<HoldingRecord[]>([])
  const [trades, setTrades] = useState<ClosedTradeRecord[]>([])
  const [analysis, setAnalysis] = useState<PortfolioAnalysis | null>(null)

  // 数据加载
  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [h, t, a] = await Promise.all([
        fetchHoldings(mode),
        fetchTrades(mode),
        fetchAnalysis(mode),
      ])
      setHoldings(h)
      setTrades(t)
      setAnalysis(a)
    } catch (err) {
      console.error('加载持仓数据失败:', err)
    } finally {
      setLoading(false)
    }
  }, [mode])

  useEffect(() => {
    loadData()
  }, [loadData])

  // 买入
  const handleBuy = async (data: BuyRequest) => {
    setActionLoading(true)
    try {
      await recordBuy(mode, data)
      message.success('买入成功')
      setBuyModalVisible(false)
      loadData()
    } catch (err: any) {
      message.error(err.message || '操作失败')
    } finally {
      setActionLoading(false)
    }
  }

  // 卖出
  const handleSell = async (data: SellRequest) => {
    setActionLoading(true)
    try {
      await recordSell(mode, data)
      message.success('卖出成功')
      setSellModalVisible(false)
      setSellDefaultCode('')
      loadData()
    } catch (err: any) {
      message.error(err.message || '操作失败')
    } finally {
      setActionLoading(false)
    }
  }

  // 删除
  const handleDelete = async (code: string) => {
    try {
      await deleteHolding(mode, code)
      message.success('删除成功')
      loadData()
    } catch (err: any) {
      message.error(err.message || '操作失败')
    }
  }

  // 从持仓表格点击卖出
  const handleSellFromTable = (code: string) => {
    setSellDefaultCode(code)
    setSellModalVisible(true)
  }

  return (
    <div data-testid="portfolio-page">
      {/* 实盘/模拟切换 */}
      <div style={{ marginBottom: 16 }}>
        <Segmented
          data-testid="portfolio-mode-switch"
          options={[
            { label: '实盘', value: 'live' },
            { label: '模拟', value: 'sim' },
          ]}
          value={mode}
          onChange={(v) => setMode(v as PortfolioMode)}
        />
      </div>

      <Spin spinning={loading}>
        <Tabs
          data-testid="portfolio-tabs"
          activeKey={activeTab}
          onChange={setActiveTab}
          items={[
            {
              key: 'overview',
              label: '持仓概览',
              children: (
                <>
                  <PortfolioSummaryCards summary={analysis?.summary} />
                  <HoldingsTable
                    holdings={holdings}
                    onSell={handleSellFromTable}
                    onDelete={handleDelete}
                  />
                </>
              ),
            },
            {
              key: 'trades',
              label: '历史交易',
              children: <TradeHistoryTable trades={trades} />,
            },
            {
              key: 'analysis',
              label: '持仓分析',
              children: (
                <>
                  <Row gutter={16}>
                    <Col xs={24} md={12}>
                      <PositionPieChart data={analysis?.position_distribution} />
                    </Col>
                    <Col xs={24} md={12}>
                      <IndustryPieChart data={analysis?.industry_distribution} />
                    </Col>
                  </Row>
                  <PortfolioEquityCurve data={analysis?.equity_curve as [string, number][]} />
                  <PortfolioDrawdown data={analysis?.drawdown_curve as [string, number][]} />
                  <PortfolioMonthlyHeatmap data={analysis?.monthly_returns} />
                </>
              ),
            },
          ]}
        />
      </Spin>

      {/* 浮动操作按钮 */}
      <FloatButton.Group shape="circle" style={{ right: 24, bottom: 24 }}>
        <FloatButton
          data-testid="buy-btn"
          icon={<PlusOutlined />}
          tooltip="买入"
          onClick={() => setBuyModalVisible(true)}
        />
        <FloatButton
          data-testid="sell-btn"
          icon={<MinusOutlined />}
          tooltip="卖出"
          onClick={() => { setSellDefaultCode(''); setSellModalVisible(true) }}
        />
      </FloatButton.Group>

      <BuyModal
        visible={buyModalVisible}
        onClose={() => setBuyModalVisible(false)}
        onConfirm={handleBuy}
        loading={actionLoading}
      />
      <SellModal
        visible={sellModalVisible}
        holdings={holdings}
        onClose={() => { setSellModalVisible(false); setSellDefaultCode('') }}
        onConfirm={handleSell}
        loading={actionLoading}
        defaultCode={sellDefaultCode}
      />
    </div>
  )
}

export default PortfolioPage
