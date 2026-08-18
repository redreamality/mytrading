# Design: First Yellow Pullback All-Cases Dashboard

## Context
最终候选分散在 9 份窗口报告中，共 98 条已平仓交易。复盘需要同时看到黄白线结构、入场与退出生命周期；仅把所有 K 线卡片平铺会造成页面过重，也难以聚焦单个动作。

## Decisions
- Decision: 案例构建作为深模块 seam
  - interface 接收报告路径、市场数据根目录和输出路径。
  - implementation 负责合并报告、按持仓周期去重、计算黄白线、恢复首回踩锚点与生命周期动作，并生成单文件 HTML。
- Decision: 一个主图配合全案例索引
  - 所有案例数据内嵌在同一 HTML；页面只绘制当前选中案例，案例索引保留全部记录并支持筛选。
  - 选择案例后同步更新 K 线、白线、黄线、止损线、动作标记和动作时间线。
- Decision: 关键动作使用稳定类型
  - `weak_anchor`、`yellow_touch`、`signal_reclaim`、`buy`、`stop_active`、`white_armed`、`exit_decision`、`sell`。
  - 未发生的动作不伪造标记；放飞关闭作为规则状态展示，不产生虚构动作。
- Decision: 离线、可测试
  - HTML 不使用 fetch/XHR，完整数据与脚本内嵌。
  - 单元测试验证案例与动作，e2e 验证筛选和案例切换后的可见状态。

## Risks / Trade-offs
- 全部案例数据较大 → 只内嵌必要字段、价格保留有限精度，并只绘制选中案例。
- 历史报告缺少白线武装日期 → 按正式参数和历史 K 线确定性重建，并在动作详情中注明为规则重放。
- 同日动作重叠 → 图上纵向错开放置，时间线完整列出所有动作。
