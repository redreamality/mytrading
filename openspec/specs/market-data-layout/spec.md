# market-data-layout Specification

## Purpose
TBD - created by archiving change add-market-data-layer. Update Purpose after archive.
## Requirements
### Requirement: Use A Segregated Data Root Layout
系统 MUST 在 `data_root` 下按数据集分区落盘（例如：K线、快照、元数据），避免不同数据集写入同一目录造成覆盖或混用。

#### Scenario: K线与快照分区落盘
- **GIVEN** `data_root=./data`
- **WHEN** 系统同时落盘 A 股个股日线与市值快照
- **THEN** 个股日线必须写入 K 线分区目录
- **AND** 市值快照必须写入快照分区目录
- **AND** 元数据（例如 provenance、失败列表）必须写入元数据分区目录

### Requirement: Produce Deterministic Paths
系统 MUST 使用确定性的路径规则存储数据，使得相同参数（市场、频率、复权口径、股票代码/日期）总能映射到同一文件路径。

#### Scenario: 相同参数映射到相同路径
- **GIVEN** 相同的 `code=000001`、`frequency=day`、`adjust=qfq`
- **WHEN** 系统计算输出文件路径
- **THEN** 输出路径必须稳定且一致（不随进程/机器随机变化）

### Requirement: Keep Raw Market Data Out Of Git By Default
系统 MUST 默认将 `data_root` 视为可再生数据缓存，并通过版本控制忽略规则避免把全量行情数据提交到仓库（除非用户显式选择提交）。

#### Scenario: 默认不提交全量行情
- **WHEN** 系统按默认配置生成 `data_root` 下的全量行情数据文件
- **THEN** 仓库默认配置必须避免这些文件进入版本控制

