## 1. Data & Config
- [x] 1.1 定义 RQ1 配置（指数=sh000001、行业=申万一级、日期范围、MA 参数、TopN、输出目录）
- [x] 1.2 实现数据缓存布局与元数据记录（source/provenance、拉取时间、覆盖日期）
- [x] 1.3 接入 sh000001 日线获取（缓存优先；mootdx→akshare 兜底；禁用 tushare）
- [x] 1.4 接入申万一级行业数据获取（行业列表 + 行业日线；同样遵循数据源优先级）

## 2. Uptrend Segmentation
- [x] 2.1 实现 MA(5/20) 上涨区间切分（含 min_segment_days、merge_gap_days）
- [x] 2.2 输出 `uptrend_segments.json`（含参数与数据覆盖范围）
- [x] 2.3 单元测试：区间起止边界、合并逻辑、极端情况（全程不上涨/全程上涨）

## 3. Rotation Analysis
- [x] 3.1 计算行业累计收益与相对强弱（excess）
- [x] 3.2 在每个上涨区间内提取 `peak_excess_date/value` 并生成轮动顺序
- [x] 3.3 生成跨区间汇总统计（平均峰值位置、TopK 频次）
- [x] 3.4 单元测试：排序稳定性、缺失行业/缺失日期处理

## 4. Report (Static)
- [x] 4.1 生成图表数据（JSON/CSV）供静态页面读取
- [x] 4.2 生成 RQ1 静态报告（HTML 优先；包含每段区间图 + 轮动表 + 汇总）
- [x] 4.3 smoke test：在小日期范围内一键生成完整报告与数据文件

## 5. Tooling / Docs
- [x] 5.1 增加命令入口（例如 `python -m rq1 ...` 或 `scripts/research/run_rq1.ps1`）并写明用法
- [x] 5.2 在 `research/rq1/` 下补充 README（研究口径、数据来源、限制、如何复现）
- [x] 5.3 为后续集成到 GitHub Pages 预留输出格式（不在本次强制集成）
