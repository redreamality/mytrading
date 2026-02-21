# mytrading 文档

mytrading 是一个股票交易研究工具，提供技术指标计算、选股策略和回测功能。

## 目录

- [技术指标库](indicators.md) - RSV、KDJ、BBI、MACD 等技术指标
- [选股策略](strategies.md) - 6 种选股策略详解
- [回测系统](backtest.md) - 策略回测与绩效评估
- [CLI 命令](cli.md) - 命令行接口参考

## 快速开始

### 安装

```bash
# 克隆项目
git clone <repo-url>
cd mytrading

# 安装依赖
uv sync
```

### 基本用法

```bash
# 选股
uv run python -m mytrading select --strategy bbi_kdj --date today

# 回测
uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30

# 数据同步
uv run python -m mytrading data sync
```

### Python API

```python
from mytrading.strategies import get_strategy
from mytrading.backtest import BacktestEngine, BacktestConfig

# 获取策略
strategy = get_strategy("bbi_kdj")

# 配置回测
config = BacktestConfig(
    initial_capital=100000,
    max_positions=5,
)

# 运行回测
engine = BacktestEngine(config)
result = engine.run(strategy, data, "2024-01-01", "2024-06-30")

print(f"总收益率: {result.metrics.total_return:.2%}")
```

## 项目结构

```
src/mytrading/
├── market_data/      # 市场数据获取
├── indicators/       # 技术指标库
│   ├── rsv.py        # RSV 未成熟随机值
│   ├── kdj.py        # KDJ 随机指标
│   ├── bbi.py        # BBI 多空指标
│   ├── macd.py       # MACD 趋势指标
│   ├── peaks.py      # 峰值检测
│   └── zx_lines.py   # 知行线
├── strategies/       # 选股策略
│   ├── base.py       # 策略基类
│   ├── registry.py   # 策略注册
│   ├── bbi_kdj.py    # 少妇战法
│   ├── peak_kdj.py   # 填坑战法
│   ├── bbi_short_long.py    # 补票战法
│   ├── breakout_volume.py   # TePu战法
│   ├── big_bullish.py       # 暴力K战法
│   └── super_b1.py          # SuperB1战法
├── backtest/         # 回测系统
│   ├── engine.py     # 回测引擎
│   ├── metrics.py    # 指标计算
│   └── report.py     # 报告生成
└── cli/              # CLI 子模块
    ├── select.py     # 选股命令
    └── backtest.py   # 回测命令

configs/
└── strategies.json   # 策略配置

scripts/
└── migrate_backtest_results.py  # 回测结果历史文件迁移

.github/workflows/
└── test.yml          # CI: 后端测试 + 前端构建 + E2E 测试

web/
├── backend/
│   ├── main.py              # FastAPI 应用入口
│   ├── routers/             # API 路由
│   │   ├── dashboard.py     # 仪表板 API
│   │   ├── selection.py     # 选股 API
│   │   ├── backtest.py      # 回测 API
│   │   ├── portfolio.py     # 持仓管理 API (#116-#118)
│   │   ├── strategy.py      # 策略配置 API
│   │   ├── data.py          # 数据同步 API
│   │   └── kline.py         # K 线 API
│   ├── services/            # 业务逻辑服务
│   │   └── portfolio_service.py  # 持仓存储与盈亏计算
│   └── schemas/             # Pydantic 数据模型
│       └── portfolio.py     # 持仓/交易/分析 Schema
└── frontend/
    ├── src/
    │   ├── pages/           # 页面组件
    │   │   └── PortfolioPage.tsx  # 持仓管理主页面 (#119)
    │   ├── components/
    │   │   └── portfolio/   # 持仓管理子组件 (#120-#124)
    │   ├── api/             # API 调用封装
    │   │   └── portfolio.ts
    │   └── types/           # TypeScript 类型定义
    │       └── portfolio.ts
    └── e2e/                 # E2E 测试
        └── portfolio.spec.ts  # 持仓管理 E2E (#125)
```

## 策略一览

| 策略名 | 中文名 | 核心逻辑 |
|--------|--------|----------|
| `bbi_kdj` | 少妇战法 | BBI 上升 + KDJ 超卖 + DIF>0 |
| `peak_kdj` | 填坑战法 | 峰值检测 + 价格回归 + KDJ 超卖 |
| `bbi_short_long` | 补票战法 | BBI 上升 + 短/长期 RSV 条件 |
| `breakout_volume` | TePu战法 | 放量突破 + KDJ + DIF>0 |
| `big_bullish` | 暴力K战法 | 长阳 + 放量 + 知行线 |
| `super_b1` | SuperB1战法 | 盘整突破 |

## 回测指标

| 指标 | 说明 |
|------|------|
| 总收益率 | 回测期间的累计收益 |
| 年化收益率 | 按 252 交易日折算的年化收益 |
| 胜率 | 盈利交易占比 |
| 最大回撤 | 权益曲线的最大回撤幅度 |
| 夏普比率 | 风险调整后收益 |
| 盈亏比 | 总盈利 / 总亏损 |

## 依赖

- Python >= 3.10
- pandas >= 2.1.0
- numpy >= 1.26.0
- scipy >= 1.11.0
- akshare >= 1.17.0
- mootdx >= 0.11.0
- matplotlib >= 3.8.0
- tqdm >= 4.66.0
