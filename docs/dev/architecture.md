# 项目架构

## 目录结构

```
src/mytrading/
├── market_data/      # 市场数据获取
│   ├── scheduler.py  # 数据同步调度器（三阶段并行）
│   ├── kline_fetch.py # K 线双源抓取（mootdx→akshare）
│   ├── index_fetch.py # 指数数据
│   ├── mktcap.py     # 市值快照（datacenter→akshare）
│   ├── weekly.py     # 周线数据
│   ├── financial.py  # 财务报表
│   ├── sector.py     # 板块数据
│   ├── provenance.py # 数据来源追踪（文件锁 + 原子写入）
│   ├── paths.py      # 路径管理
│   └── network.py    # 网络配置
├── indicators/       # 技术指标库
│   ├── rsv.py        # RSV
│   ├── kdj.py        # KDJ（scipy.signal.lfilter 向量化）
│   ├── bbi.py        # BBI
│   ├── macd.py       # MACD
│   ├── peaks.py      # 峰值检测
│   └── zx_lines.py   # 知行线
├── strategies/       # 选股策略
│   ├── base.py       # 策略基类 StrategyBase
│   ├── registry.py   # 策略注册（装饰器 @register）
│   ├── bbi_kdj.py    # 少妇战法（含 precompute_signals 优化）
│   ├── peak_kdj.py   # 填坑战法
│   ├── bbi_short_long.py
│   ├── breakout_volume.py
│   ├── big_bullish.py
│   └── super_b1.py
├── backtest/         # 回测系统
│   ├── engine.py     # 回测引擎
│   ├── metrics.py    # 指标计算
│   └── report.py     # JSON/HTML 报告生成
├── stoploss/         # 止损模块
├── portfolio/        # 持仓管理
├── cli/              # CLI 子模块
│   ├── select.py     # 选股命令
│   └── backtest.py   # 回测命令
└── cli_main.py       # CLI 主入口

configs/
└── strategies.json   # 策略参数配置

.github/workflows/
├── test.yml          # CI 测试
└── daily-run.yml     # 每日自动同步 + 选股
```

## 依赖

- Python >= 3.10
- pandas >= 2.1.0, numpy >= 1.26.0, scipy >= 1.11.0
- akshare >= 1.17.0（东方财富数据）
- mootdx >= 0.11.0（通达信数据）
- matplotlib >= 3.8.0, tqdm >= 4.66.0
