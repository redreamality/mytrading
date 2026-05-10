# market-uptrend-segmentation Specification

## Purpose
TBD - created by archiving change add-rq1-uptrend-rotation-report. Update Purpose after archive.
## Requirements
### Requirement: Segment sh000001 Uptrend Periods
系统 MUST 能基于 `sh000001` 的日线收盘价序列，识别“上涨区间”并输出区间列表。

#### Scenario: MA 上涨区间切分
- **GIVEN** 输入为 `sh000001` 的交易日序列与 `close` 值
- **WHEN** 使用默认算法 `MA(short)=5, MA(long)=20` 并按 `MA(short) > MA(long)` 判定处于上涨趋势
- **THEN** 系统输出的每个上涨区间必须是满足该条件的连续交易日区间
- **AND** 每个区间必须包含 `start_date` 与 `end_date`

### Requirement: Configure Uptrend Segmentation Parameters
系统 MUST 支持配置上涨区间切分参数，以便在不改代码的情况下进行研究口径调整。

#### Scenario: 调整 MA 参数与过滤参数
- **GIVEN** 用户提供 `ma_short`, `ma_long`, `min_segment_days`, `merge_gap_days`
- **WHEN** 重新运行区间切分
- **THEN** 输出区间列表必须随参数改变而更新
- **AND** 输出中必须记录实际使用的参数值

### Requirement: Deterministic Segment Output
在输入数据与参数不变时，系统 MUST 生成确定性的区间输出（排序与边界一致），用于复现与对比实验。

#### Scenario: 同输入同输出
- **GIVEN** 相同的 `sh000001` 输入数据与相同参数
- **WHEN** 运行区间切分两次
- **THEN** 产生的区间列表在内容与顺序上必须一致

