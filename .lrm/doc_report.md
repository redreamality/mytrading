# Documentation Report

## 变更范围
- 涉及文件: 35+ 个文件变更（含实现提交 + 后续优化提交）
- 实现功能: #48(高级参数面板), #51(Spinner+计时器), #53(结果保存), #54(参数覆盖), #75(策略配置页面), #76(Schema API), #94-98(后端集成测试)
- 核心优化: KDJ 向量化(scipy.lfilter)、BBIKDJStrategy.precompute_signals 预计算、kline_fetch 重构(_find_mismatch_dates 提取、_force_disable_proxies 抽取到 network.py)

## 代码级文档

### 后端 Python 文件

- [x] `web/backend/routers/strategy.py`: 已有模块 docstring + 端点 docstring，无需修改
- [x] `web/backend/schemas/strategy.py`: 添加 ABOUTME 注释 + 补全 StrategyConfigItem/StrategyParamSchema/StrategySchemaResponse 的 Attributes docstring
- [x] `web/backend/schemas/backtest.py`: BacktestStatusEvent Attributes docstring 含 result_id 字段说明，无需修改
- [x] `web/backend/services/strategy_service.py`: 添加 ABOUTME 注释 + Feature 编号说明
- [x] `web/backend/services/backtest_service.py`: 已有完善 docstring（_save_backtest_result, run_backtest_task），无需修改
- [x] `web/backend/tests/test_backtest.py`: 已有模块级 docstring + 各测试类/方法 docstring
- [x] `web/backend/tests/test_strategy.py`: 已有模块级 docstring + 各测试类/方法 docstring
- [x] `web/backend/tests/test_dashboard.py`: 已有模块级 docstring + 各测试类/方法 docstring
- [x] `web/backend/tests/test_selection.py`: 已有模块级 docstring + 各测试类/方法 docstring
- [x] `web/backend/tests/test_data.py`: 已有模块级 docstring + 各测试类/方法 docstring

### 前端 TypeScript 文件

- [x] `web/frontend/src/components/backtest/AdvancedParamsPanel.tsx`: 已有 ABOUTME + JSDoc，无需修改
- [x] `web/frontend/src/components/strategy/StrategyCard.tsx`: 已有 ABOUTME + JSDoc，无需修改
- [x] `web/frontend/src/api/strategy.ts`: 已有 ABOUTME + 完整 JSDoc（@returns, @throws），无需修改
- [x] `web/frontend/src/api/backtest.ts`: 已有 ABOUTME + 完整 JSDoc（4 个函数），无需修改
- [x] `web/frontend/src/types/strategy.ts`: 已有 ABOUTME + 接口字段 JSDoc，无需修改
- [x] `web/frontend/src/types/backtest.ts`: 已有 ABOUTME + 完整接口/字段 JSDoc，无需修改
- [x] `web/frontend/src/pages/BacktestPage.tsx`: 已有 ABOUTME（含 Feature 编号）+ 子组件 JSDoc，无需修改
- [x] `web/frontend/src/pages/StrategyConfigPage.tsx`: 已有 ABOUTME + Feature 编号，无需修改

### E2E 测试文件

- [x] `web/frontend/e2e/backtest-advanced.spec.ts`: 已有 ABOUTME 注释
- [x] `web/frontend/e2e/backtest-execution.spec.ts`: 已有 ABOUTME 注释
- [x] `web/frontend/e2e/backtest-save.spec.ts`: 已有 ABOUTME 注释
- [x] `web/frontend/e2e/strategy-config.spec.ts`: 已有 ABOUTME 注释
- [x] `web/frontend/e2e/strategy-schema.spec.ts`: 已有 ABOUTME 注释

### 核心库文件

- [x] `src/mytrading/backtest/engine.py`: 添加 ABOUTME 注释（回测引擎核心模块描述）
- [x] `src/mytrading/strategies/base.py`: 添加 ABOUTME 注释（选股策略基类描述）
- [x] `src/mytrading/strategies/bbi_kdj.py`: 添加 ABOUTME 注释（BBI-KDJ 策略描述 + 预计算优化）
- [x] `src/mytrading/market_data/scheduler.py`: 添加 ABOUTME 注释（数据同步调度器描述）
- [x] `src/mytrading/market_data/kline_fetch.py`: 已有 ABOUTME，无需修改
- [x] `src/mytrading/indicators/kdj.py`: 已有 ABOUTME + 完善 docstring，无需修改
- [x] `tests/test_strategies.py`: 已有模块 docstring，无需修改
- [x] `tests/test_indicators.py`: 已有模块 docstring，无需修改
- [x] `tests/test_fetch_performance.py`: 已有模块 docstring，无需修改

## 项目级文档

- [x] README.md: 已包含最新 Web UI 页面说明和 API 端点表，无需修改
- [x] docs/backtest.md: **更新** — 新增「回测结果自动保存」和「Web API」章节（含策略参数覆盖说明）
- [x] docs/strategies.md: **更新** — 新增「Web 策略配置页面」和「策略参数 Schema API」章节
- [ ] CHANGELOG.md: 项目无此文件，跳过
- [ ] API 参考文档: 项目无独立 API 文档，跳过（API 信息已在 README 和 docs 中补充）
- [ ] 架构文档: 项目无独立架构文档，跳过

## 本次文档变更摘要

本次文档更新主要覆盖以下方面：

### ABOUTME 注释新增（6 个文件）
1. `web/backend/schemas/strategy.py` — 策略配置响应模型描述
2. `web/backend/services/strategy_service.py` — 策略配置服务 + Feature 编号
3. `src/mytrading/backtest/engine.py` — 回测引擎核心模块
4. `src/mytrading/strategies/base.py` — 选股策略抽象基类
5. `src/mytrading/strategies/bbi_kdj.py` — BBI-KDJ 策略 + 预计算优化
6. `src/mytrading/market_data/scheduler.py` — 数据同步调度器

### Docstring 补全（1 个文件）
1. `web/backend/schemas/strategy.py` — 为 StrategyConfigItem、StrategyParamSchema、StrategySchemaResponse 补全 Attributes 说明

### 项目文档更新（2 个文件）
1. `docs/backtest.md` — 新增回测结果自动保存（#53）+ Web API 说明（#54 参数覆盖）
2. `docs/strategies.md` — 新增策略配置页面（#75）+ Schema API（#76）说明

## 备注

1. 前端所有文件已有完善的 ABOUTME 注释和 JSDoc，本次无需修改
2. 后端 router/schemas/services/backtest 多数文件已有完善 docstring，仅 strategy.py 的 schemas 和 service 需要增强
3. 类型注解完整性：所有 Python 文件使用 `from __future__ import annotations`；所有 TypeScript 文件有完整的接口定义
4. 文档风格一致性：
   - Python 后端使用模块级 `"""docstring"""` 作为文件描述 + `# ABOUTME:` 注释
   - TypeScript 前端使用 `// ABOUTME:` 注释 + JSDoc
   - 核心库使用 NumpyDoc style docstring + `# ABOUTME:` 注释
