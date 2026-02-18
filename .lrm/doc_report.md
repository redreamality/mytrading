# Documentation Report

## 变更范围
- 涉及文件: 37 个文件变更（14 个新建 + 6 个修改 + 核心库多文件增强）
- 实现功能: 回测模块核心 (#44, #45, #46, #47, #49, #50, #52, #55) + 策略配置 API (#74) + 数据状态 API (#82)

## 代码级文档

### 后端 Python 文件

- [x] `web/backend/schemas/backtest.py`: 为 BacktestRunRequest 添加 Attributes docstring + Field description；为 BacktestTaskResponse 和 BacktestStatusEvent 添加详细 Attributes 文档
- [x] `web/backend/routers/data.py`: 增强模块级 docstring 描述；为 get_data_status 端点添加详细功能说明
- [x] `web/backend/routers/strategy.py`: 已有完善 docstring，无需修改
- [x] `web/backend/routers/backtest.py`: 已有完善 docstring，无需修改
- [x] `web/backend/schemas/strategy.py`: 已有完善 docstring，无需修改
- [x] `web/backend/schemas/data.py`: 已有完善 docstring，无需修改
- [x] `web/backend/services/strategy_service.py`: 已有完善 docstring，无需修改
- [x] `web/backend/services/backtest_service.py`: 已有完善 docstring (含 Args/Returns/Raises)，无需修改
- [x] `web/backend/services/dashboard_service.py`: 已有完善 docstring，无需修改
- [x] `web/backend/main.py`: 已有详细模块和函数文档，无需修改
- [x] `web/backend/tests/test_backtest.py`: 已有模块级 docstring + 测试方法 docstring
- [x] `web/backend/tests/test_strategy.py`: 已有模块级 docstring + 测试方法 docstring
- [x] `web/backend/tests/test_data.py`: 已有模块级 docstring + 测试方法 docstring

### 前端 TypeScript 文件

- [x] `web/frontend/src/types/backtest.ts`: 添加 ABOUTME 注释 + 所有接口和字段的 JSDoc 注释
- [x] `web/frontend/src/api/backtest.ts`: 添加 ABOUTME 注释 + 三个函数的完整 JSDoc（@param, @returns, @throws）
- [x] `web/frontend/src/pages/BacktestPage.tsx`: 添加 ABOUTME 注释（含 Feature 编号）+ BacktestProgress 子组件 JSDoc

### 核心库文件

- [x] `src/mytrading/io_utils.py`: 添加模块级 docstring + 三个函数（ensure_dir, read_json, write_json）的 Google style docstring
- [x] `src/mytrading/market_data/provenance.py`: 添加模块级 docstring + utc_now_iso/ProvenanceStore.record/get 的 docstring
- [x] `src/mytrading/backtest/engine.py`: 已有完善文档（模块 docstring + 所有 class/method 文档），无需修改
- [x] `src/mytrading/strategies/base.py`: 已有完善文档（NumpyDoc style），无需修改
- [x] `src/mytrading/strategies/bbi_kdj.py`: 已有完善文档，无需修改
- [x] `src/mytrading/indicators/kdj.py`: 已有完善文档（NumpyDoc style），无需修改
- [x] `src/mytrading/market_data/kline_fetch.py`: 已有完善文档，无需修改
- [x] `src/mytrading/market_data/scheduler.py`: 已有完善模块级文档 + Usage 说明，无需修改

## 项目级文档

- [ ] README.md: 项目根目录无此文件，跳过
- [ ] CHANGELOG.md: 项目无此文件，跳过
- [ ] API 参考文档: 项目无独立 API 文档，跳过
- [ ] 架构文档: 项目无独立架构文档，跳过

## 备注

1. 项目 Python 文件已统一使用模块级 docstring 作为文件描述约定（非 ABOUTME 注释），后端文件沿用此风格
2. 前端 TypeScript 文件使用 `// ABOUTME:` 注释作为文件描述约定
3. 大部分新建文件在实现时已包含了良好的文档，本轮主要补充了：
   - Pydantic 模型的 Field description 和 Attributes docstring
   - 前端类型和 API 文件的完整 JSDoc
   - 核心库工具函数的 docstring
4. 类型注解检查：所有 Python 函数均有完整类型注解（`from __future__ import annotations`）；TypeScript 文件有完整的接口定义
