# 项目架构

## 目录结构

```
.
├── src/
│   ├── mytrading/
│   │   ├── market_data/      # 市场数据获取与同步
│   │   ├── close_decision/   # 日终决策候选、模型组合与决策包
│   │   ├── indicators/       # 技术指标库
│   │   ├── strategies/       # 选股策略
│   │   ├── backtest/         # 回测系统
│   │   ├── stoploss/         # 止损模块
│   │   ├── portfolio/        # 持仓管理
│   │   ├── cli/              # CLI 子模块
│   │   └── cli_main.py       # CLI 主入口
│   └── rq1/                  # RQ1 研究流水线源码包
├── tests/                    # 单元测试
├── configs/                  # 配置文件
├── scripts/
│   ├── ops/                  # 数据同步、导入、检查脚本
│   ├── backtest/             # 回测辅助脚本
│   └── research/             # RQ1 研究脚本
├── docs/
│   ├── dev/                  # 开发文档
│   ├── domain/               # 交易原则与战法笔记
│   └── research/             # 研究主题说明
├── research/
│   └── rq1/                  # RQ1 工作区（README、cache、output）
├── data/                     # 市场数据缓存（默认 data_root）
├── artifacts/                # 选股、回测、组合等生成结果
├── third_party/              # 第三方源码镜像
└── .github/workflows/        # CI 与定时任务
```

## 依赖

- Python >= 3.10
- pandas >= 2.1.0, numpy >= 1.26.0, scipy >= 1.11.0
- akshare >= 1.17.0（东方财富数据）
- mootdx >= 0.11.0（通达信数据）
- matplotlib >= 3.8.0, tqdm >= 4.66.0
