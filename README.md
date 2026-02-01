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
```

## 文档

详细文档见 [docs/](docs/index.md)：

- [技术指标库](docs/indicators.md) - RSV、KDJ、BBI、MACD 等
- [选股策略](docs/strategies.md) - 6 种选股策略详解
- [回测系统](docs/backtest.md) - 策略回测与绩效评估
- [CLI 命令](docs/cli.md) - 命令行接口参考

## 数据目录

数据默认存储在 `data/`（已 gitignore），可通过 `MYTRADING_DATA_ROOT` 环境变量或 `--data-root` 参数指定。

## RQ1 研究

RQ1 研究流水线详见 `RQ1/README.md`。
