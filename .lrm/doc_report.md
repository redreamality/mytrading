# Documentation Report — Iteration 20

## 变更范围
- 涉及文件: backtest_service.py, test_backtest.py, EquityCurveChart.tsx, DrawdownChart.tsx, BacktestResultPage.tsx, BacktestPage.tsx, backtest.ts, backtest-result-robust.spec.ts, backtest-edge-cases.spec.ts

## 代码级文档
- [x] `web/backend/services/backtest_service.py`: ABOUTME ✓、模块 docstring ✓、所有新增函数 (`_translate_error`, `_check_data_available`) 有 docstring + 类型注解 ✓、Feature 引用注释 ✓
- [x] `web/backend/tests/test_backtest.py`: ABOUTME ✓、模块 docstring ✓、新增测试类 (`TestEquityCurveSave`, `TestNoDataValidation`, `TestSSEChineseError`, `TestGetResultCompat`) 均有 docstring ✓
- [x] `web/frontend/src/components/backtest/EquityCurveChart.tsx`: ABOUTME ✓、JSDoc ✓、Feature #111 容错注释 ✓
- [x] `web/frontend/src/components/backtest/DrawdownChart.tsx`: ABOUTME ✓、JSDoc ✓、Feature #112 容错注释 ✓
- [x] `web/frontend/src/pages/BacktestResultPage.tsx`: ABOUTME ✓、`extractDates()` 有 JSDoc (#113) ✓
- [x] `web/frontend/src/pages/BacktestPage.tsx`: ABOUTME ✓、Feature #130 localStorage 常量和 useEffect 有注释 ✓
- [x] `web/frontend/src/types/backtest.ts`: ABOUTME ✓、新增 `period?` 字段有 JSDoc (#113) ✓
- [x] `web/frontend/e2e/backtest-result-robust.spec.ts`: ABOUTME ✓、Mock 数据和测试分组有注释 ✓
- [x] `web/frontend/e2e/backtest-edge-cases.spec.ts`: ABOUTME ✓、Mock 数据和测试分组有注释 ✓

## 项目级文档
- [x] `docs/backtest.md`: 更新了以下章节：
  - 「回测结果自动保存」：补充 `equity_curve`、`start_date`/`end_date`、`result_id` 字段说明，增加旧格式兼容说明
  - 「JSON 报告」输出示例：添加 `result_id`、`start_date`/`end_date`、`equity_curve` 字段
  - 新增「容错与错误处理」章节：覆盖 #111, #112 图表容错、#113 日期兼容、#128 数据预检查 422、#129 SSE 中文错误、#130 localStorage 持久化、#132 单笔交易热力图
- [ ] `README.md`: 项目根目录无此文件，跳过
- [ ] `CHANGELOG.md`: 项目无此文件，跳过

## 备注
- 所有变更的源代码文件已具备完善的 ABOUTME 注释、docstring/JSDoc 和类型注解，无需额外添加代码级文档
- `web/backend/routers/backtest.py` 和 `web/backend/schemas/backtest.py` 未在本轮 diff 中修改，但已有完整文档，无需更新
- 本轮文档工作主要集中在 `docs/backtest.md` 的项目级文档更新
