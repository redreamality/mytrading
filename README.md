# mytrading

个人股票交易研究工具，提供技术指标计算、选股策略和回测功能。

## 快速开始

```bash
# 安装依赖
uv sync

# 同步数据
uv run python -m mytrading data sync

# 选股
uv run python -m mytrading select --strategy bbi_kdj

# 回测
uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30

# 日终决策
uv run python -m mytrading decision --date today
```

## 文档

详细文档见 [docs/](docs/index.md)：

- [技术指标库](docs/indicators.md) - RSV、KDJ、BBI、MACD 等
- [选股策略](docs/strategies.md) - 主力策略、可选策略与知行因子策略说明
- [回测系统](docs/backtest.md) - 策略回测与绩效评估
- [日终决策底座](openspec/changes/add-close-decision-foundation/proposal.md) - 收盘后生成次日计划的能力边界
- [CLI 命令](docs/cli.md) - 命令行接口参考
- [交易策略原则](docs/domain/交易策略.md) - 交易范围、信号与风控约束
- [系统规划](docs/domain/交易系统规划.md) - 仓库与自动化演进规划

## 目录约定

- 市场数据缓存默认存储在 `data/`，可通过 `MYTRADING_DATA_ROOT` 环境变量或 `--data-root` 参数指定。
- 选股、回测、组合等生成结果默认写入 `artifacts/`。
- RQ1 研究工作区位于 `research/rq1/`，其中 `cache/` 和 `output*/` 默认不纳入 Git。

## RQ1 研究

RQ1 研究流水线详见 `research/rq1/README.md`。
