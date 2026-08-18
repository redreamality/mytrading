## 1. Shared Entry Gate
- [x] 1.1 新增统一黄白线策略包装层，覆盖 `select`、`select_single` 与 `precompute_signals`
- [x] 1.2 为预计算信号实现按股票向量化的日期过滤，缺失黄线时 fail closed
- [x] 1.3 在因子快照、命中项和策略元数据中暴露统一门槛结果

## 2. Strategy Integration
- [x] 2.1 让注册表、配置工厂和 `get_all_strategies` 的运行时实例强制经过统一门槛
- [x] 2.2 保持个股黄白线门槛与 0AMV gate 的组合顺序和元数据独立
- [x] 2.3 修复 `bbi_kdj_line_lifecycle` 的 80/114 历史窗口不一致

## 3. Validation
- [x] 3.1 增加通过/失败/历史不足三类统一门槛单元测试
- [x] 3.2 增加逐票与预计算一致性测试，使用不带 `zx_white` / `zx_yellow` 的原始 OHLCV
- [x] 3.3 增加全部已配置策略都经过统一门槛的注册表测试
- [x] 3.4 增加选股、回测和日终候选共享门槛的集成测试
- [x] 3.5 复算 2026-08-17 候选，确认江苏神通和其他不合格候选被过滤
- [x] 3.6 运行目标测试与全量测试

## 4. Documentation
- [x] 4.1 更新策略文档，声明黄白线趋势是全部策略的统一入场前提
