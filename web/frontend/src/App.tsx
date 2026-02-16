import { Routes, Route, Navigate } from 'react-router-dom'
import AppLayout from './components/AppLayout'
import ErrorBoundary from './components/ErrorBoundary'
import DashboardPage from './pages/DashboardPage'
import SelectionPage from './pages/SelectionPage'
import BacktestPage from './pages/BacktestPage'
import StrategyConfigPage from './pages/StrategyConfigPage'
import DataManagementPage from './pages/DataManagementPage'

function App() {
  return (
    <ErrorBoundary>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/selection" element={<SelectionPage />} />
          <Route path="/backtest" element={<BacktestPage />} />
          <Route path="/strategy-config" element={<StrategyConfigPage />} />
          <Route path="/data-management" element={<DataManagementPage />} />
        </Route>
      </Routes>
    </ErrorBoundary>
  )
}

export default App
