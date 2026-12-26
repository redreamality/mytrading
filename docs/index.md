# mytrading 文档

## 快速开始

```bash
uv sync                                                    # 安装依赖
uv run python -m mytrading data sync --daily               # 同步数据
uv run python -m mytrading select --strategy bbi_kdj --date today  # 选股
uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30  # 回测
```

## 用户文档

- [每日数据更新](daily-ops.md) - 数据同步怎么跑、怎么查
- [CLI 命令参考](cli.md) - 所有命令的用法和参数
- [选股策略](strategies.md) - 主力策略、可选策略与知行因子策略说明
- [回测系统](backtest.md) - 回测配置、运行和报告
- [技术指标](indicators.md) - RSV、KDJ、BBI、MACD 等指标概念

## 领域文档

- [日线交易框架](domain/交易框架.md) - 收盘决策、模拟账户和规则验证
- [隔日交易台](../artifacts/research/p6_regime/index.html) - 每日模拟计划、可检索的买卖记录和策略检验
- [0AMV 与隔日防守](../artifacts/research/p6_regime/README.md) - 普跌时机、白线触发、组合与单票的差异
- [退出、候选排序与仓位复核](research/line-lifecycle-decisions.md) - 同入场对照、五席重放与压力测试
- [隔日反弹与日内复核](../artifacts/research/p5_overnight/README.md) - 普跌入场、两池对照、卖点和资金回放
- [从上方触线防守](../artifacts/research/p5_white/README.md) - BBI、知行白线和成交压力
- [S1 卖点模型研究](research/s1-exit-model.md) - 同期限归因和止损重叠

- [交易策略](domain/交易策略.md) - 市场范围、信号定义、风控原则
- [交易系统规划](domain/交易系统规划.md) - 仓库结构、自动化与演进方向
- [网页展示原则](domain/网页展示原则.md) - 静态展示约束与展示深度
- [战法笔记](domain/战法笔记/) - 各策略来源与原始笔记

## 研究文档

- [研究资料目录](research/README.md) - RQ、策略实验和逐股调研的分类与阅读顺序
- [RQ1 研究工作区](../research/rq1/README.md) - MA 趋势区间内行业轮动分析
- [RQ2 研究工作区](../research/rq2/README.md) - 涨价品种 + 财报印证漏斗及严格 OOS
- [RQ3 研究工作区](../research/rq3/README.md) - 财报双击、价格拉伸和领先字段
- [研究方法审计](research/project-research-audit.md) - 源码、产物和历史结论的事实核对
- [研究问题](research/研究问题.txt) - 最初提出的研究问题摘要

## 开发文档

- [项目架构](dev/architecture.md) - 目录结构、模块职责、依赖关系
- [Python API](dev/api.md) - 策略、回测、指标的编程接口
- [数据管线](dev/data-pipeline.md) - 数据源、容错机制、存储结构、故障排查
