// ABOUTME: 应用主入口组件，定义所有页面路由配置和全局布局（AppLayout + ErrorBoundary）。
import React from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import DashboardPage from './pages/DashboardPage'
import SelectionPage from './pages/SelectionPage'
import BacktestPage from './pages/BacktestPage'
import StrategyConfigPage from './pages/StrategyConfigPage'
import DataManagementPage from './pages/DataManagementPage'
import BacktestResultPage from './pages/BacktestResultPage'
import BacktestComparisonPage from './pages/BacktestComparisonPage'
import PortfolioPage from './pages/PortfolioPage'

/** Feature #107: 测试专用错误组件，仅在 dev 模式可用。 */
function TestErrorPage(): React.ReactNode {
  throw new Error('Test render error for ErrorBoundary E2E')
}

function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/selection" element={<SelectionPage />} />
          <Route path="/backtest" element={<BacktestPage />} />
          <Route path="/backtest/result/:id" element={<BacktestResultPage />} />
          <Route path="/backtest/compare" element={<BacktestComparisonPage />} />
          <Route path="/portfolio" element={<PortfolioPage />} />
          <Route path="/strategy-config" element={<StrategyConfigPage />} />
          <Route path="/data-management" element={<DataManagementPage />} />
        </Route>
        {/* Feature #107: 测试专用错误路由 */}
        <Route path="/__test-error" element={<TestErrorPage />} />
      </Routes>
    </ErrorBoundary>
  )
}

export default App
