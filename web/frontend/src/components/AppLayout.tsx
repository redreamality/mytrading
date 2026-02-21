// ABOUTME: 应用全局布局组件，包含侧边栏导航菜单、顶部标题栏和内容区域。
import { Layout, Menu } from 'antd'
import {
  DashboardOutlined,
  StockOutlined,
  LineChartOutlined,
  WalletOutlined,
  SettingOutlined,
  DatabaseOutlined,
} from '@ant-design/icons'
import { Outlet, useNavigate, useLocation } from 'react-router-dom'

const { Header, Sider, Content } = Layout

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '仪表板' },
  { key: '/selection', icon: <StockOutlined />, label: '选股' },
  { key: '/backtest', icon: <LineChartOutlined />, label: '回测' },
  { key: '/portfolio', icon: <WalletOutlined />, label: '持仓管理' },
  { key: '/strategy-config', icon: <SettingOutlined />, label: '策略配置' },
  { key: '/data-management', icon: <DatabaseOutlined />, label: '数据管理' },
]

function AppLayout() {
  const navigate = useNavigate()
  const location = useLocation()

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider>
        <div style={{
          height: 32,
          margin: 16,
          color: '#fff',
          fontSize: 18,
          textAlign: 'center',
          fontWeight: 'bold',
        }}>
          mytrading
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header style={{
          background: '#fff',
          padding: '0 24px',
          fontSize: 16,
        }}>
          {menuItems.find(item => item.key === location.pathname)?.label ?? 'mytrading Web'}
        </Header>
        <Content style={{
          margin: 24,
          padding: 24,
          background: '#fff',
          borderRadius: 8,
        }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  )
}

export default AppLayout
