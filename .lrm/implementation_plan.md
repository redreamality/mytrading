# Iteration 22 实施计划：Portfolio 持仓管理模块 (#116-#125)

## 概述

本轮实现 Portfolio 持仓管理模块的全部 10 个功能，包括后端 CRUD API、交易记录、持仓分析聚合，以及前端页面（持仓概览、历史交易、分析可视化、手动操作）和样式。

**目标功能**：#116, #117, #118, #119, #120, #121, #122, #123, #124, #125

**进度预期**：107/142 → 117/142 (75% → 82.4%)

---

## 功能清单

| ID | 描述 | 依赖 | 类型 |
|----|------|------|------|
| #116 | 后端 /api/portfolio CRUD 接口（实盘/模拟分开存储） | #1 ✅ | 后端 |
| #117 | 后端交易记录 API（买入/卖出/盈亏计算） | #116 | 后端 |
| #118 | 后端持仓分析聚合接口（总资产/仓位/行业/曲线/热力图） | #116, #117 | 后端 |
| #119 | 前端 PortfolioPage 路由 + 侧边栏 + Tab 切换（实盘/模拟） | #1 ✅, #7 ✅ | 前端 |
| #120 | 前端持仓概览（表格 + 汇总卡片） | #118, #119 | 前端 |
| #121 | 前端历史交易记录表格（排序/筛选/统计） | #117, #119 | 前端 |
| #122 | 前端持仓分析可视化（饼图/曲线/热力图） | #118, #119 | 前端 |
| #123 | 前端手动操作（添加/修改/删除/买卖记录） | #116, #117, #119 | 前端 |
| #124 | Portfolio 页面样式（卡片/表格/图表/响应式） | #119, #120 | 样式 |
| #125 | E2E 测试（路由/Tab/CRUD/图表） | #119-#123 | 测试 |

---

## Step 1: 后端数据层 — Portfolio 存储服务

### 文件：`web/backend/services/portfolio_service.py`（新建）

Portfolio 数据存储在 `output/portfolio/` 目录下 JSON 文件，实盘和模拟分开：

```
output/portfolio/
├── live/                   # 实盘模式
│   ├── holdings.json       # 当前持仓列表
│   ├── trades.json         # 已平仓交易记录
│   └── config.json         # 组合配置（初始资金等）
└── sim/                    # 模拟模式
    ├── holdings.json
    ├── trades.json
    └── config.json
```

### 核心函数签名

```python
from __future__ import annotations
from pathlib import Path

OUTPUT_DIR = Path("output/portfolio")

def _get_mode_dir(mode: str) -> Path:
    """获取模式目录路径。mode: 'live' | 'sim'"""

def _load_json(path: Path) -> list | dict:
    """安全加载 JSON，不存在则返回空列表/字典"""

def _save_json(path: Path, data: list | dict) -> None:
    """原子写入 JSON"""

# --- 配置 ---
def get_portfolio_config(mode: str = "live") -> dict:
    """获取组合配置。默认初始资金 100 万"""

def update_portfolio_config(mode: str, config: dict) -> dict:
    """更新组合配置"""

# --- 持仓 CRUD (#116) ---
def list_holdings(mode: str = "live") -> list[dict]:
    """获取当前持仓列表，含计算字段（cost_basis, market_value, pnl 等）"""

def get_holding(mode: str, code: str) -> dict | None:
    """获取单个持仓"""

def create_holding(mode: str, data: dict) -> dict:
    """创建持仓记录（手动添加）。重复代码返回 409 错误"""

def update_holding(mode: str, code: str, data: dict) -> dict:
    """更新持仓记录（如现价、名称、行业）"""

def delete_holding(mode: str, code: str) -> bool:
    """删除持仓记录"""

# --- 交易记录 (#117) ---
def record_buy(mode: str, data: dict) -> dict:
    """记录买入操作。若该股票已有持仓：追加持仓（加权平均买入价）"""

def record_sell(mode: str, data: dict) -> dict:
    """
    记录卖出操作：
    1. 验证持仓存在且股数充足
    2. 计算盈亏：gross_pnl = (sell_price - buy_price) * shares
    3. 计算收益率：return_pct = (sell_price - buy_price) / buy_price
    4. 计算持仓天数：holding_days = (sell_date - buy_date).days
    5. 全部卖出 → 删除持仓；部分卖出 → 减少股数
    6. 归入 trades.json
    """

def list_trades(mode: str = "live") -> list[dict]:
    """获取已平仓交易列表"""

# --- 持仓分析 (#118) ---
def get_portfolio_analysis(mode: str = "live") -> dict:
    """
    聚合分析返回：
    - summary: 总资产/总盈亏/总盈亏率/可用资金/持仓数/总仓位比例
    - holdings: 持仓列表（含仓位比例）
    - position_distribution: [{name: "代码 名称", value: 市值}, ...]
    - industry_distribution: [{name: "行业", value: 合计市值}, ...]
    - equity_curve: 从 trades 和 holdings 推算权益变化
    - drawdown_curve: 从 equity_curve 计算回撤
    - monthly_returns: 从 trades 按月统计收益率
    """
```

### 盈亏计算详细逻辑（#117）

```python
def record_sell(mode, data):
    holdings = _load_json(...)
    holding = find_by_code(holdings, data["code"])

    # 验证
    if not holding:
        raise NotFoundError("持仓不存在")
    if data["shares"] > holding["shares"]:
        raise ValidationError("卖出股数超过持仓股数")

    # 计算盈亏
    from datetime import datetime
    buy_date = datetime.strptime(holding["buy_date"], "%Y-%m-%d").date()
    sell_date = datetime.strptime(data["sell_date"], "%Y-%m-%d").date()

    gross_pnl = (data["sell_price"] - holding["buy_price"]) * data["shares"]
    return_pct = (data["sell_price"] - holding["buy_price"]) / holding["buy_price"]
    holding_days = (sell_date - buy_date).days

    trade = {
        "code": data["code"],
        "name": holding.get("name", ""),
        "buy_date": holding["buy_date"],
        "sell_date": data["sell_date"],
        "buy_price": holding["buy_price"],
        "sell_price": data["sell_price"],
        "shares": data["shares"],
        "return_pct": round(return_pct, 6),
        "holding_days": holding_days,
        "exit_reason": data.get("exit_reason", ""),
        "strategy_name": holding.get("strategy_name", ""),
        "gross_pnl": round(gross_pnl, 2),
        "net_pnl": round(gross_pnl, 2),  # 简化版，不计手续费
    }

    # 更新持仓
    if data["shares"] == holding["shares"]:
        holdings.remove(holding)  # 全部卖出
    else:
        holding["shares"] -= data["shares"]  # 部分卖出

    # 保存
    _save_json(holdings_path, holdings)
    trades = _load_json(trades_path)
    trades.append(trade)
    _save_json(trades_path, trades)

    return trade
```

---

## Step 2: 后端 Schema 定义

### 文件：`web/backend/schemas/portfolio.py`（新建）

```python
from __future__ import annotations
from pydantic import BaseModel, Field

# --- 配置 ---
class PortfolioConfig(BaseModel):
    initial_cash: float = 1000000.0
    mode: str = "live"

class PortfolioConfigUpdate(BaseModel):
    initial_cash: float | None = None

# --- 持仓 (#116) ---
class HoldingCreate(BaseModel):
    code: str = Field(..., description="股票代码")
    name: str = Field(default="", description="股票名称")
    buy_date: str = Field(..., description="买入日期 YYYY-MM-DD")
    buy_price: float = Field(..., gt=0, description="买入价格")
    shares: int = Field(..., gt=0, description="买入股数")
    strategy_name: str = Field(default="", description="策略名称")
    industry: str = Field(default="", description="行业")

class HoldingUpdate(BaseModel):
    current_price: float | None = None
    name: str | None = None
    industry: str | None = None

class HoldingRecord(BaseModel):
    code: str
    name: str = ""
    buy_date: str
    buy_price: float
    shares: int
    current_price: float = 0.0
    strategy_name: str = ""
    industry: str = ""
    created_at: str = ""
    cost_basis: float = 0.0
    market_value: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    position_ratio: float = 0.0

# --- 交易记录 (#117) ---
class BuyRequest(BaseModel):
    code: str
    name: str = ""
    buy_date: str
    buy_price: float = Field(..., gt=0)
    shares: int = Field(..., gt=0)
    strategy_name: str = ""
    industry: str = ""

class SellRequest(BaseModel):
    code: str
    sell_date: str
    sell_price: float = Field(..., gt=0)
    shares: int = Field(..., gt=0)
    exit_reason: str = ""

class ClosedTradeRecord(BaseModel):
    code: str
    name: str = ""
    buy_date: str
    sell_date: str
    buy_price: float
    sell_price: float
    shares: int
    return_pct: float
    holding_days: int
    exit_reason: str = ""
    strategy_name: str = ""
    gross_pnl: float = 0.0
    net_pnl: float = 0.0

# --- 持仓分析 (#118) ---
class PortfolioSummary(BaseModel):
    total_assets: float
    total_market_value: float
    available_cash: float
    total_pnl: float
    total_pnl_pct: float
    position_count: int
    total_position_ratio: float

class DistributionItem(BaseModel):
    name: str
    value: float

class MonthlyReturn(BaseModel):
    month: str
    return_pct: float

class PortfolioAnalysis(BaseModel):
    summary: PortfolioSummary
    holdings: list[HoldingRecord]
    position_distribution: list[DistributionItem]
    industry_distribution: list[DistributionItem]
    equity_curve: list[list]
    drawdown_curve: list[list]
    monthly_returns: list[MonthlyReturn]
```

---

## Step 3: 后端路由

### 文件：`web/backend/routers/portfolio.py`（新建）

```python
router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])

# 持仓 CRUD (#116)
GET  /api/portfolio/holdings?mode=live         → list_holdings
GET  /api/portfolio/holdings/{code}?mode=live  → get_holding
POST /api/portfolio/holdings?mode=live         → create_holding
PUT  /api/portfolio/holdings/{code}?mode=live  → update_holding
DEL  /api/portfolio/holdings/{code}?mode=live  → delete_holding

# 交易记录 (#117)
POST /api/portfolio/buy?mode=live              → record_buy
POST /api/portfolio/sell?mode=live             → record_sell
GET  /api/portfolio/trades?mode=live           → list_trades

# 持仓分析 (#118)
GET  /api/portfolio/analysis?mode=live         → get_analysis

# 配置
GET  /api/portfolio/config?mode=live           → get_config
PUT  /api/portfolio/config?mode=live           → update_config
```

### 修改文件：`web/backend/main.py`

在 backtest 路由注册下方（第 126 行之后）添加：

```python
# Feature 116-118: Portfolio API
from web.backend.routers.portfolio import router as portfolio_router
app.include_router(portfolio_router)
```

---

## Step 4: 后端单元测试

### 文件：`web/backend/tests/test_portfolio.py`（新建）

测试用例（~25 个），使用 `tmp_path` 隔离数据：

```python
# --- #116: CRUD ---
test_create_holding()               # POST 创建持仓成功，返回 201
test_create_holding_duplicate()     # 重复代码返回 409
test_list_holdings_empty()          # 空列表返回 []
test_list_holdings()                # 返回持仓列表含计算字段
test_get_holding()                  # 返回单个持仓
test_get_holding_not_found()        # 不存在返回 404
test_update_holding()               # PUT 更新 current_price
test_delete_holding()               # DELETE 删除成功
test_mode_isolation()               # live/sim 数据隔离

# --- #117: 交易记录 ---
test_record_buy_new()               # 买入新股票创建持仓
test_record_buy_existing()          # 买入已有股票追加（加权平均）
test_record_sell_full()             # 全部卖出 → 删除持仓 + 生成交易记录
test_record_sell_partial()          # 部分卖出 → 减少股数
test_record_sell_no_holding()       # 无持仓卖出返回 404
test_record_sell_exceed_shares()    # 超额卖出返回 422
test_sell_pnl_calculation()         # 验证盈亏计算精度
test_list_trades_empty()            # 空交易列表
test_list_trades()                  # 返回交易记录列表

# --- #118: 持仓分析 ---
test_analysis_empty()               # 无持仓时 summary 显示初始资金
test_analysis_summary()             # 总资产/总盈亏/可用资金正确
test_analysis_position_distribution()  # 仓位分布数据
test_analysis_industry_distribution()  # 行业分布数据
test_analysis_monthly_returns()     # 月度收益统计
```

---

## Step 5: 前端页面路由 + 导航 (#119)

### 修改文件：`web/frontend/src/components/AppLayout.tsx`

添加导航项（在"回测"之后，"策略配置"之前）：

```tsx
import { WalletOutlined } from '@ant-design/icons'

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '仪表板' },
  { key: '/selection', icon: <StockOutlined />, label: '选股' },
  { key: '/backtest', icon: <LineChartOutlined />, label: '回测' },
  { key: '/portfolio', icon: <WalletOutlined />, label: '持仓管理' },  // ← 新增
  { key: '/strategy-config', icon: <SettingOutlined />, label: '策略配置' },
  { key: '/data-management', icon: <DatabaseOutlined />, label: '数据管理' },
]
```

### 修改文件：`web/frontend/src/App.tsx`

添加路由（在 backtest 路由组之后）：

```tsx
import PortfolioPage from './pages/PortfolioPage'

// Routes 中添加：
<Route path="/portfolio" element={<PortfolioPage />} />
```

---

## Step 6: 前端类型定义

### 文件：`web/frontend/src/types/portfolio.ts`（新建）

```typescript
export interface HoldingRecord {
  code: string
  name: string
  buy_date: string
  buy_price: number
  shares: number
  current_price: number
  strategy_name: string
  industry: string
  created_at: string
  cost_basis: number
  market_value: number
  unrealized_pnl: number
  unrealized_pnl_pct: number
  position_ratio: number
}

export interface ClosedTradeRecord {
  code: string
  name: string
  buy_date: string
  sell_date: string
  buy_price: number
  sell_price: number
  shares: number
  return_pct: number
  holding_days: number
  exit_reason: string
  strategy_name: string
  gross_pnl: number
  net_pnl: number
}

export interface PortfolioSummary {
  total_assets: number
  total_market_value: number
  available_cash: number
  total_pnl: number
  total_pnl_pct: number
  position_count: number
  total_position_ratio: number
}

export interface DistributionItem {
  name: string
  value: number
}

export interface MonthlyReturn {
  month: string
  return_pct: number
}

export interface PortfolioAnalysis {
  summary: PortfolioSummary
  holdings: HoldingRecord[]
  position_distribution: DistributionItem[]
  industry_distribution: DistributionItem[]
  equity_curve: [string, number][]
  drawdown_curve: [string, number][]
  monthly_returns: MonthlyReturn[]
}

export type PortfolioMode = 'live' | 'sim'
```

---

## Step 7: 前端 API 层

### 文件：`web/frontend/src/api/portfolio.ts`（新建）

```typescript
const BASE = '/api/portfolio'

export async function fetchHoldings(mode: PortfolioMode = 'live'): Promise<HoldingRecord[]>
export async function createHolding(mode: PortfolioMode, data: HoldingCreate): Promise<HoldingRecord>
export async function updateHolding(mode: PortfolioMode, code: string, data: HoldingUpdate): Promise<HoldingRecord>
export async function deleteHolding(mode: PortfolioMode, code: string): Promise<void>
export async function recordBuy(mode: PortfolioMode, data: BuyRequest): Promise<HoldingRecord>
export async function recordSell(mode: PortfolioMode, data: SellRequest): Promise<ClosedTradeRecord>
export async function fetchTrades(mode: PortfolioMode = 'live'): Promise<ClosedTradeRecord[]>
export async function fetchAnalysis(mode: PortfolioMode = 'live'): Promise<PortfolioAnalysis>
```

---

## Step 8: 前端 PortfolioPage 主页面 (#119)

### 文件：`web/frontend/src/pages/PortfolioPage.tsx`（新建）

页面结构：

```tsx
function PortfolioPage() {
  const [mode, setMode] = useState<PortfolioMode>('live')
  const [activeTab, setActiveTab] = useState('overview')
  const [buyModalVisible, setBuyModalVisible] = useState(false)
  const [sellModalVisible, setSellModalVisible] = useState(false)

  // 数据加载
  const { holdings, trades, analysis, loading, refresh } = usePortfolioData(mode)

  return (
    <div data-testid="portfolio-page">
      {/* 实盘/模拟切换 (#119) */}
      <Segmented
        data-testid="portfolio-mode-switch"
        options={[
          { label: '实盘', value: 'live' },
          { label: '模拟', value: 'sim' },
        ]}
        value={mode}
        onChange={(v) => setMode(v as PortfolioMode)}
      />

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
                  onSell={(code) => { setSelectedCode(code); setSellModalVisible(true) }}
                  onDelete={(code) => handleDelete(code)}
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
                  <Col span={12}><PositionPieChart data={analysis?.position_distribution} /></Col>
                  <Col span={12}><IndustryPieChart data={analysis?.industry_distribution} /></Col>
                </Row>
                <PortfolioEquityCurve data={analysis?.equity_curve} />
                <PortfolioDrawdown data={analysis?.drawdown_curve} />
                <PortfolioMonthlyHeatmap data={analysis?.monthly_returns} />
              </>
            ),
          },
        ]}
      />

      {/* 浮动操作按钮 (#123) */}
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
          onClick={() => setSellModalVisible(true)}
        />
      </FloatButton.Group>

      <BuyModal visible={buyModalVisible} onClose={...} onConfirm={handleBuy} />
      <SellModal visible={sellModalVisible} holdings={holdings} onClose={...} onConfirm={handleSell} />
    </div>
  )
}
```

---

## Step 9: 前端组件详细设计

### 目录：`web/frontend/src/components/portfolio/`（新建）

#### PortfolioSummaryCards.tsx (#120)
- 3 个 `Card` + `Statistic` 组件
- 总资产（中性色）、总盈亏（盈绿亏红）、可用资金（中性色）
- 网格布局 `Row gutter={16}` / `Col span={8}`
- `data-testid`: `portfolio-summary-cards`, `total-assets`, `total-pnl`, `available-cash`

#### HoldingsTable.tsx (#120)
- Ant Design `Table` 组件
- 列：代码、名称、买入价、现价、浮动盈亏(元)、浮动盈亏(%)、仓位比例、操作
- 操作列：编辑/卖出/删除按钮
- 空状态：`<Empty description="暂无持仓" />`
- 盈亏颜色编码：盈利 `#52c41a`、亏损 `#ff4d4f`
- `data-testid`: `holdings-table`

#### TradeHistoryTable.tsx (#121)
- 列：代码、名称、买入日期、卖出日期、买入价、卖出价、股数、收益率、持仓天数、策略、退出原因
- 排序：卖出日期(默认降序)、收益率、持仓天数
- 筛选按钮组：全部/盈利/亏损/按策略
- 底部统计行：总笔数、胜率、平均收益率、平均持仓天数
- `data-testid`: `trade-history-table`, `trade-filter-all`, `trade-filter-profit`, `trade-filter-loss`, `trade-stats`

#### PositionPieChart.tsx / IndustryPieChart.tsx (#122)
- 使用 ECharts 饼图（与项目已有图表库一致）
- 空数据占位：`<Empty description="暂无分布数据" />`
- `data-testid`: `position-pie-chart`, `industry-pie-chart`

#### PortfolioEquityCurve.tsx (#122)
- ECharts 折线图，X 轴日期，Y 轴权益值
- 空数据占位：`暂无权益曲线数据`
- `data-testid`: `portfolio-equity-curve`

#### PortfolioDrawdown.tsx (#122)
- ECharts 面积图，X 轴日期，Y 轴回撤百分比（负值）
- 红色填充区域表示回撤
- `data-testid`: `portfolio-drawdown-chart`

#### PortfolioMonthlyHeatmap.tsx (#122)
- 类似现有 `MonthlyHeatmap` 组件的年份×月份矩阵
- 绿色=盈利，红色=亏损，深浅=大小
- `data-testid`: `portfolio-monthly-heatmap`

#### BuyModal.tsx (#123)
- Modal 表单字段：股票代码(必填)、名称、买入日期(默认今天)、买入价格(>0)、股数(>0)、策略名称、行业
- 从选股结果加入时：自动填入 code/name/strategy_name，价格留空提示"请输入第二天开盘价"
- `data-testid`: `buy-modal`, `buy-form-code`, `buy-form-price`, `buy-form-shares`, `buy-confirm-btn`

#### SellModal.tsx (#123)
- Modal 表单字段：股票代码(从持仓下拉选择)、卖出日期(默认今天)、卖出价格(>0)、卖出股数(≤持仓)、退出原因
- 实时预览盈亏金额
- `data-testid`: `sell-modal`, `sell-form-code`, `sell-form-price`, `sell-form-shares`, `sell-confirm-btn`, `sell-pnl-preview`

---

## Step 10: 样式规范 (#124)

| 样式项 | 规范 |
|--------|------|
| 汇总卡片 | `Card` + `Statistic`，3列 `Row gutter={16} / Col span={8}` |
| 表格 | Ant Design `Table` bordered，斑马纹 |
| 图表容器 | Card 包裹，固定高度 300-400px |
| Tab 切换 | Ant Design `Tabs`，默认动画 |
| 盈亏色彩 | 盈利 `#52c41a`、亏损 `#ff4d4f`、持平 `#999` |
| 响应式 | 汇总卡片 xs=24 sm=12 md=8，图表 xs=24 md=12 |
| `data-testid` | 所有关键元素添加 `data-testid` |

---

## Step 11: E2E 测试 (#125)

### 文件：`web/frontend/e2e/portfolio.spec.ts`（新建）

测试用例（~15 个）：

```typescript
// --- 路由和导航 (#119) ---
test('侧边栏包含持仓管理导航入口')              // 验证菜单项存在，点击跳转 /portfolio
test('直接访问 /portfolio 页面正常加载')         // 页面加载无报错，Tab 可见

// --- 实盘/模拟 Tab 切换 (#119) ---
test('实盘/模拟模式切换')                        // 切换后数据独立加载
test('概览/历史/分析 子Tab 切换')                // 3 个子 Tab 均可切换

// --- 持仓 CRUD (#120, #123) ---
test('空持仓显示占位提示')                       // "暂无持仓"文本可见
test('买入操作：弹窗表单创建持仓')               // 点击买入 → 填表 → 提交 → 列表更新
test('持仓列表显示正确计算字段')                  // 验证浮动盈亏/仓位比例
test('删除持仓')                                 // 确认删除后列表更新
test('卖出操作：计算盈亏并移入历史')             // 卖出 → 持仓减少 → 历史增加

// --- 历史交易 (#121) ---
test('历史交易表格排序')                         // 按收益率排序
test('历史交易筛选：盈利/亏损')                  // 点击筛选按钮
test('历史交易统计汇总')                         // 验证统计信息

// --- 持仓分析 (#122) ---
test('持仓分析图表渲染')                         // 饼图/曲线/热力图 canvas 可见
test('空持仓分析显示占位')                       // 无数据提示

// --- 样式 (#124) ---
test('汇总卡片网格布局')                         // 3 列布局验证
test('盈亏颜色编码')                             // 盈利绿/亏损红
```

---

## 需要修改/创建的文件列表

### 新建文件（18 个）

| # | 文件路径 | 功能 |
|---|----------|------|
| 1 | `web/backend/schemas/portfolio.py` | Pydantic 请求/响应模型 |
| 2 | `web/backend/services/portfolio_service.py` | 持仓存储和业务逻辑 |
| 3 | `web/backend/routers/portfolio.py` | FastAPI 路由 |
| 4 | `web/backend/tests/test_portfolio.py` | 后端单元测试 |
| 5 | `web/frontend/src/types/portfolio.ts` | TypeScript 类型定义 |
| 6 | `web/frontend/src/api/portfolio.ts` | API 调用封装 |
| 7 | `web/frontend/src/pages/PortfolioPage.tsx` | 主页面 |
| 8 | `web/frontend/src/components/portfolio/PortfolioSummaryCards.tsx` | 汇总卡片 |
| 9 | `web/frontend/src/components/portfolio/HoldingsTable.tsx` | 持仓表格 |
| 10 | `web/frontend/src/components/portfolio/TradeHistoryTable.tsx` | 历史交易表格 |
| 11 | `web/frontend/src/components/portfolio/PositionPieChart.tsx` | 仓位分布饼图 |
| 12 | `web/frontend/src/components/portfolio/IndustryPieChart.tsx` | 行业分布饼图 |
| 13 | `web/frontend/src/components/portfolio/PortfolioEquityCurve.tsx` | 权益曲线 |
| 14 | `web/frontend/src/components/portfolio/PortfolioDrawdown.tsx` | 回撤曲线 |
| 15 | `web/frontend/src/components/portfolio/PortfolioMonthlyHeatmap.tsx` | 月度热力图 |
| 16 | `web/frontend/src/components/portfolio/BuyModal.tsx` | 买入弹窗 |
| 17 | `web/frontend/src/components/portfolio/SellModal.tsx` | 卖出弹窗 |
| 18 | `web/frontend/e2e/portfolio.spec.ts` | E2E 测试 |

### 修改文件（3 个）

| 文件路径 | 修改内容 |
|----------|----------|
| `web/backend/main.py` | 第 126 行后添加 portfolio 路由注册（3 行） |
| `web/frontend/src/App.tsx` | 添加 import + Route（2 行） |
| `web/frontend/src/components/AppLayout.tsx` | 添加 import + 导航项（2 行） |

---

## TDD 测试策略

1. **先写后端单元测试** → 红（失败）
2. **实现后端 service + router + schema** → 绿（通过）
3. **先写 E2E 测试框架** → 红
4. **实现前端组件** → 绿
5. **运行全量回归** → 确认无破坏

---

## 编码规范检查清单

- [ ] `from __future__ import annotations` 在所有后端文件
- [ ] 函数签名有完整类型注解
- [ ] snake_case (Python) / camelCase (TypeScript)
- [ ] data-testid 属性供 E2E 测试定位
- [ ] 错误处理遵循 Feature #105/106 统一格式
- [ ] 前端使用 Ant Design 组件保持一致性
- [ ] 图表使用 ECharts（与 K 线图一致）
- [ ] 所有界面文本使用中文
- [ ] 大文件少量多次编辑
- [ ] 修改交互后加 E2E 测试

---

## 回归风险评估

### 可能受影响的已有功能
1. 侧边栏导航（添加新菜单项）
2. 路由配置（添加新路由）
3. 前端构建（新增组件和 ECharts 引用）

### 需回归验证的 E2E 测试
- `navigation.spec.ts` — 导航功能
- `web-server.spec.ts` — 服务器基础
- `dashboard-api.spec.ts` — 仪表板
- `selection.spec.ts` — 选股
- `backtest.spec.ts` — 回测

### 风险等级：**低**
- 新增模块完全独立，不修改已有服务核心逻辑
- 仅在 3 个文件中追加代码（不修改已有代码）

---

## i18n 清单（#141 要求）

| 位置 | 中文文本 |
|------|----------|
| 导航 | "持仓管理" |
| 模式 | "实盘" / "模拟" |
| 子Tab | "持仓概览" / "历史交易" / "持仓分析" |
| 卡片 | "总资产" / "总盈亏" / "可用资金" |
| 持仓表列 | "代码" / "名称" / "买入价" / "现价" / "浮动盈亏" / "仓位比例" / "操作" |
| 交易表列 | "买入日期" / "卖出日期" / "收益率" / "持仓天数" / "策略" / "退出原因" |
| 筛选 | "全部" / "盈利" / "亏损" |
| 统计 | "总交易笔数" / "胜率" / "平均收益" / "平均持仓天数" |
| 按钮 | "买入" / "卖出" / "编辑" / "删除" / "确认" / "取消" |
| 占位 | "暂无持仓" / "暂无交易记录" / "暂无分析数据" |
| 提示 | "买入成功" / "卖出成功" / "删除成功" / "操作失败" |
| 确认 | "确认删除该持仓？" |
