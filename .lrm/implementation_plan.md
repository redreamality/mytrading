# 实施计划：初始化 web/frontend 项目 + 解除 Feature #1 构建阻塞

## 0. 背景：为什么选这个任务

### 当前状态
- **33 个功能全部未通过**（0/33），进度 0%
- **3 轮迭代连续失败**，原因相同：`web/frontend` 目录不存在
- **Build 命令**（`cd web/frontend && pnpm install && pnpm build`）无法执行
- Feature #1 后端已实现，单元测试 157/157 全通过

### 阻塞分析
Feature #1 是 **32 个功能的直接或间接依赖**。Feature #1 无法通过 = 所有功能都无法通过。而 Feature #1 无法通过的唯一原因是前端项目不存在导致 build 失败。

### 本次任务目标
初始化 `web/frontend` React 项目，使其满足：
1. `pnpm install` 成功
2. `pnpm build` 生成 `dist/` 目录（含 index.html + JS/CSS assets）
3. 前端包含基础的 App 框架（路由、导航、空页面），为后续功能实现打基础
4. **Feature #1 的 Verifier 可以通过 build 检查**

## 1. 功能编号和描述

| 字段 | 值 |
|------|-----|
| 关联 Features | #1（直接解除构建阻塞）, #7（静态文件服务） |
| 模块 | web-frontend |
| 描述 | 初始化 React 18 + Vite + TypeScript 前端项目，包含基础框架和导航结构 |
| 依赖 | 无 |
| 解除阻塞 | #1-#33 的 build 检查 |

## 2. 需要创建的文件列表

### 2.1 项目配置文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/package.json` | 项目配置，定义依赖和脚本 |
| `web/frontend/tsconfig.json` | TypeScript 编译配置 |
| `web/frontend/tsconfig.node.json` | Node 环境 TS 配置（Vite 使用） |
| `web/frontend/vite.config.ts` | Vite 构建配置（含 API proxy） |
| `web/frontend/index.html` | 入口 HTML |
| `web/frontend/.gitignore` | 忽略 node_modules、dist 等 |

### 2.2 源代码文件

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/src/main.tsx` | React 入口，挂载 App |
| `web/frontend/src/App.tsx` | 根组件，含 React Router + Ant Design ConfigProvider |
| `web/frontend/src/vite-env.d.ts` | Vite 类型声明 |
| `web/frontend/src/pages/DashboardPage.tsx` | 仪表板页面（空壳） |
| `web/frontend/src/pages/SelectionPage.tsx` | 选股页面（空壳） |
| `web/frontend/src/pages/BacktestPage.tsx` | 回测页面（空壳） |
| `web/frontend/src/pages/StrategyConfigPage.tsx` | 策略配置页面（空壳） |
| `web/frontend/src/pages/DataManagementPage.tsx` | 数据管理页面（空壳） |
| `web/frontend/src/components/AppLayout.tsx` | 布局组件（Ant Design Layout + Sider 导航） |
| `web/frontend/src/components/ErrorBoundary.tsx` | 全局错误边界（PRD FR-12 要求） |

### 2.3 Playwright 配置（为后续 e2e 测试准备）

| 文件路径 | 说明 |
|----------|------|
| `web/frontend/playwright.config.ts` | Playwright 基础配置 |
| `web/frontend/e2e/.gitkeep` | 占位，e2e 测试目录 |

## 3. 具体实现方案

### 3.1 package.json

```json
{
  "name": "mytrading-web",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "lint": "tsc --noEmit"
  },
  "dependencies": {
    "antd": "^5.22.0",
    "react": "^18.3.0",
    "react-dom": "^18.3.0",
    "react-router-dom": "^6.28.0",
    "@ant-design/icons": "^5.5.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "typescript": "^5.6.0",
    "vite": "^6.0.0",
    "@playwright/test": "^1.49.0"
  }
}
```

**设计决策**：
- React 18（PRD 要求）
- Ant Design 5.x（PRD 要求，中文友好）
- Vite 6（最新稳定版，快速构建）
- 暂不引入 ECharts、Zustand、ky — 等实际需要图表/状态管理/API 调用时再添加（YAGNI）
- Playwright 放在 devDependencies 备用

### 3.2 vite.config.ts

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:18066',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
})
```

**要点**：
- 开发模式 proxy `/api` 到 FastAPI 后端（PRD §6 集成方式）
- build 输出到 `dist/`，与 `web/backend/main.py` 中 `_mount_static_files` 的路径一致

### 3.3 tsconfig.json

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "isolatedModules": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "noUncheckedSideEffectImports": true,
    "baseUrl": ".",
    "paths": {
      "@/*": ["src/*"]
    }
  },
  "include": ["src"]
}
```

### 3.4 tsconfig.node.json

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2023"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "isolatedModules": true,
    "moduleDetection": "force",
    "noEmit": true,
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "noUncheckedSideEffectImports": true
  },
  "include": ["vite.config.ts"]
}
```

### 3.5 index.html

```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>mytrading Web</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

### 3.6 src/main.tsx

```tsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ConfigProvider } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import App from './App'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ConfigProvider locale={zhCN}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </ConfigProvider>
  </React.StrictMode>,
)
```

**要点**：
- Ant Design ConfigProvider 设置中文 locale（PRD §5.3 界面使用中文）
- BrowserRouter 用于 SPA 路由

### 3.7 src/App.tsx

```tsx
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
```

**路由结构**（与 PRD §5.3 导航结构一致）：
- `/dashboard` — 仪表板
- `/selection` — 选股
- `/backtest` — 回测
- `/strategy-config` — 策略配置
- `/data-management` — 数据管理
- `/` → 重定向到 `/dashboard`

### 3.8 src/components/AppLayout.tsx

```tsx
import { Layout, Menu } from 'antd'
import {
  DashboardOutlined,
  StockOutlined,
  LineChartOutlined,
  SettingOutlined,
  DatabaseOutlined,
} from '@ant-design/icons'
import { Outlet, useNavigate, useLocation } from 'react-router-dom'

const { Header, Sider, Content } = Layout

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '仪表板' },
  { key: '/selection', icon: <StockOutlined />, label: '选股' },
  { key: '/backtest', icon: <LineChartOutlined />, label: '回测' },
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
```

### 3.9 src/components/ErrorBoundary.tsx

```tsx
import React from 'react'
import { Button, Result } from 'antd'

interface Props {
  children: React.ReactNode
}

interface State {
  hasError: boolean
}

class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError(): State {
    return { hasError: true }
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error('ErrorBoundary caught:', error, errorInfo)
  }

  render() {
    if (this.state.hasError) {
      return (
        <Result
          status="error"
          title="页面渲染异常"
          subTitle="请刷新重试"
          extra={
            <Button type="primary" onClick={() => window.location.reload()}>
              刷新
            </Button>
          }
        />
      )
    }
    return this.props.children
  }
}

export default ErrorBoundary
```

### 3.10 页面空壳（5 个文件）

每个页面以 Ant Design 的 `Typography.Title` + 简短说明作为占位：

**DashboardPage.tsx**:
```tsx
import { Typography } from 'antd'

function DashboardPage() {
  return (
    <div>
      <Typography.Title level={3}>系统概览</Typography.Title>
      <Typography.Paragraph type="secondary">
        仪表板功能开发中，将显示数据状态、策略状态、最近选股/回测摘要。
      </Typography.Paragraph>
    </div>
  )
}

export default DashboardPage
```

**SelectionPage.tsx**:
```tsx
import { Typography } from 'antd'

function SelectionPage() {
  return (
    <div>
      <Typography.Title level={3}>选股</Typography.Title>
      <Typography.Paragraph type="secondary">
        选股功能开发中，将支持策略选择、日期设置、一键选股。
      </Typography.Paragraph>
    </div>
  )
}

export default SelectionPage
```

**BacktestPage.tsx**:
```tsx
import { Typography } from 'antd'

function BacktestPage() {
  return (
    <div>
      <Typography.Title level={3}>回测</Typography.Title>
      <Typography.Paragraph type="secondary">
        回测功能开发中，将支持策略回测、参数配置、结果可视化。
      </Typography.Paragraph>
    </div>
  )
}

export default BacktestPage
```

**StrategyConfigPage.tsx**:
```tsx
import { Typography } from 'antd'

function StrategyConfigPage() {
  return (
    <div>
      <Typography.Title level={3}>策略配置</Typography.Title>
      <Typography.Paragraph type="secondary">
        策略配置功能开发中，将支持策略参数管理和启用/禁用控制。
      </Typography.Paragraph>
    </div>
  )
}

export default StrategyConfigPage
```

**DataManagementPage.tsx**:
```tsx
import { Typography } from 'antd'

function DataManagementPage() {
  return (
    <div>
      <Typography.Title level={3}>数据管理</Typography.Title>
      <Typography.Paragraph type="secondary">
        数据管理功能开发中，将显示数据同步状态和提供同步操作。
      </Typography.Paragraph>
    </div>
  )
}

export default DataManagementPage
```

### 3.11 修复 web/backend/main.py 的 SPA fallback

当前 `spa_fallback` 返回 `JSONResponse`，但 Feature #7 要求返回真正的 `index.html`。需要修改为：

```python
from starlette.responses import FileResponse

@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    index_file = dist_dir / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), media_type="text/html")
    return JSONResponse(
        content={"detail": "Frontend not built"},
        status_code=404,
    )
```

这样前端构建后，访问任何非 `/api` 路径都会返回 `index.html`，由前端 React Router 处理路由。

### 3.12 .gitignore (web/frontend/)

```
node_modules/
dist/
*.local
```

### 3.13 playwright.config.ts

```typescript
import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: 'html',
  use: {
    baseURL: 'http://127.0.0.1:18066',
    trace: 'on-first-retry',
  },
})
```

### 3.14 vite-env.d.ts

```typescript
/// <reference types="vite/client" />
```

## 4. TDD 测试策略

### 4.1 构建验证（最高优先级）

```bash
# 确保 pnpm install 成功
cd web/frontend && pnpm install

# 确保 pnpm build 成功并生成 dist/
cd web/frontend && pnpm build
ls web/frontend/dist/index.html  # 必须存在
ls web/frontend/dist/assets/     # 必须有 JS/CSS 文件
```

### 4.2 后端集成测试更新

需检查 `web/backend/tests/test_main.py` 中已有的 `TestStaticFiles` 测试是否与 SPA fallback 修改兼容。如果原测试 mock 了 dist 目录并验证 JSON 响应，则需要更新测试期望值为 FileResponse。

### 4.3 E2E 测试（确保 Feature #1 端到端可用）

现有 `web/backend/tests/test_e2e_server.py` 已测试无 dist 时的行为。构建前端后，可增加测试验证：
- 启动服务后访问根路径，验证返回 HTML（含 `<div id="root">`）
- 验证 `/assets/` 下的静态资源可访问（JS/CSS 返回 200）

**注意**：e2e 测试依赖 `pnpm build` 已执行。在 CI 中需先构建前端再运行 e2e。

### 4.4 测试执行命令

```bash
# 1. 构建前端
cd web/frontend && pnpm install && pnpm build

# 2. 后端单元测试（含新增测试）
uv run pytest web/backend/tests/ -v

# 3. 全量回归测试
uv run pytest tests/ -v

# 4. E2E 服务器测试
uv run pytest web/backend/tests/test_e2e_server.py -v
```

## 5. 编码规范检查清单

### Python（web/backend/main.py 修改）
- [ ] `from __future__ import annotations` 在文件顶部
- [ ] 函数签名包含完整类型注解
- [ ] 中/英混合文档字符串
- [ ] snake_case 函数名

### TypeScript/React（新文件）
- [ ] 严格模式 TypeScript（`strict: true`）
- [ ] 函数组件使用 `function` 声明（非箭头函数，保持可读性和 debugger 友好）
- [ ] 中文 UI 文本（PRD §5.3 界面使用中文）
- [ ] 每个文件 export default 一个组件
- [ ] 文件行数合理（单文件不超过 200 行）
- [ ] 组件命名 PascalCase，文件名 PascalCase.tsx

### 项目约定
- [ ] pnpm 作为 Node 包管理器（CLAUDE.md）
- [ ] 修改交互细节后有对应 e2e 测试验证行为（CLAUDE.md）
- [ ] 不依赖外部 CDN，所有资源打包（PRD §5.4）

## 6. 回归风险评估

### 6.1 可能受影响的已有功能

| 区域 | 风险 | 说明 |
|------|------|------|
| `web/backend/main.py` SPA fallback | **中** | 修改 `spa_fallback` 从 JSONResponse 改为 FileResponse。需验证现有后端测试中 mock dist 的测试是否需要调整 |
| 现有 16 个后端单元测试 | **低** | `test_main.py` 中 `TestStaticFiles` 测试了 dist 不存在的情况，需确认不会因 import 变化而失败 |
| 现有 141 个项目测试 | **无** | 前端初始化不影响 Python 核心模块 |
| E2E 服务器测试 | **低** | `test_e2e_server.py` 测试的是无 dist 时的行为，初始化前端不影响（dist 在 .gitignore 中，测试环境不会自动存在） |
| pyproject.toml hatch build | **无** | `packages = ["src/rq1", "src/mytrading", "web"]` 已包含 `web`，不需要修改 |

### 6.2 回归验证测试

```bash
# 完整回归
uv run pytest tests/ -v         # 141 个核心测试
uv run pytest web/backend/tests/ -v  # 16+ 个后端测试

# 构建验证
cd web/frontend && pnpm install && pnpm build

# E2E 验证（需先 build）
uv run pytest web/backend/tests/test_e2e_server.py -v
```

## 7. 实现步骤顺序

1. **Step 1**: 创建 `web/frontend/` 目录结构（`src/pages/`, `src/components/`, `e2e/`）
2. **Step 2**: 创建 `package.json`
3. **Step 3**: 创建 TypeScript 配置（`tsconfig.json`, `tsconfig.node.json`）
4. **Step 4**: 创建 `vite.config.ts`
5. **Step 5**: 创建 `index.html`
6. **Step 6**: 创建 `.gitignore`
7. **Step 7**: 创建 `src/vite-env.d.ts`
8. **Step 8**: 创建 `src/main.tsx`
9. **Step 9**: 创建 `src/components/ErrorBoundary.tsx`
10. **Step 10**: 创建 `src/components/AppLayout.tsx`
11. **Step 11**: 创建 5 个页面空壳（`src/pages/*.tsx`）
12. **Step 12**: 创建 `src/App.tsx`
13. **Step 13**: 创建 `playwright.config.ts` 和 `e2e/.gitkeep`
14. **Step 14**: 执行 `pnpm install`（安装依赖）
15. **Step 15**: 执行 `pnpm build`（验证构建成功）
16. **Step 16**: 修改 `web/backend/main.py`（SPA fallback 改为 FileResponse）
17. **Step 17**: 检查并更新后端测试（如需要）
18. **Step 18**: 运行后端测试 `uv run pytest web/backend/tests/ -v`
19. **Step 19**: 运行全量回归 `uv run pytest tests/ -v`
20. **Step 20**: 运行 E2E 服务器测试验证完整流程

## 8. 预期效果

### Build 命令（Verifier 检查项）
```bash
cd web/frontend && pnpm install && pnpm build  # ✅ 成功
```

### Feature #1 验证步骤
- Step 1: `mytrading web` 启动 ✅（已实现）
- Step 2: 输出包含 `http://127.0.0.1:18066` ✅（已实现）
- Step 3: 输出包含 `Ctrl+C` ✅（已实现）
- Step 4: `http://127.0.0.1:18066` 返回 200 ✅（已实现 + 本次修复 SPA fallback）

### 连锁解锁
Feature #1 通过后，以下功能的**后端代码已就绪**，可立即或很快通过验证：
- **#2** `--port` 参数 — 后端已实现
- **#3** `--no-open` 参数 — 后端已实现
- **#4** 端口占用检测 — 后端已实现
- **#5** 优雅关闭 — 后端已实现
- **#7** 静态文件服务 — 本次实现后 SPA fallback 正确返回 index.html
- **#8** GZip 中间件 — 后端已实现
- **#9** 请求日志中间件 — 后端已实现

预计本次实施后可从 0/33 推进到 **7-8/33**（~21-24%）。

## 9. 文件修改汇总

| 文件路径 | 操作 | 预计行数 |
|----------|------|---------|
| `web/frontend/package.json` | **新建** | ~30 行 |
| `web/frontend/tsconfig.json` | **新建** | ~25 行 |
| `web/frontend/tsconfig.node.json` | **新建** | ~18 行 |
| `web/frontend/vite.config.ts` | **新建** | ~20 行 |
| `web/frontend/index.html` | **新建** | ~12 行 |
| `web/frontend/.gitignore` | **新建** | ~5 行 |
| `web/frontend/src/vite-env.d.ts` | **新建** | ~1 行 |
| `web/frontend/src/main.tsx` | **新建** | ~15 行 |
| `web/frontend/src/App.tsx` | **新建** | ~25 行 |
| `web/frontend/src/components/AppLayout.tsx` | **新建** | ~55 行 |
| `web/frontend/src/components/ErrorBoundary.tsx` | **新建** | ~45 行 |
| `web/frontend/src/pages/DashboardPage.tsx` | **新建** | ~15 行 |
| `web/frontend/src/pages/SelectionPage.tsx` | **新建** | ~15 行 |
| `web/frontend/src/pages/BacktestPage.tsx` | **新建** | ~15 行 |
| `web/frontend/src/pages/StrategyConfigPage.tsx` | **新建** | ~15 行 |
| `web/frontend/src/pages/DataManagementPage.tsx` | **新建** | ~15 行 |
| `web/frontend/playwright.config.ts` | **新建** | ~18 行 |
| `web/frontend/e2e/.gitkeep` | **新建** | 0 行 |
| `web/backend/main.py` | **修改** | ~5 行变更（SPA fallback 改为 FileResponse） |
| **总计** | | ~350 行（新建） + ~5 行（修改） |
