# repository-layout Specification

## Purpose
TBD - created by archiving change refactor-repo-layout. Update Purpose after archive.
## Requirements
### Requirement: Use A Canonical Top-Level Repository Layout
系统 MUST 使用清晰的顶层目录职责划分，以区分源码、文档、研究工作区、脚本、数据缓存和生成产物，避免继续把资料和入口文件直接堆放在仓库根目录。

#### Scenario: Root-level domain docs are relocated under docs
- **GIVEN** 仓库根目录存在长期维护的领域文档与战法笔记
- **WHEN** 仓库完成目录整理
- **THEN** 这些文档必须位于 `docs/` 下的专用子目录
- **AND** 根目录不再保留这些文档的主副本

### Requirement: Use `research/rq1` As The Canonical RQ1 Workspace
系统 MUST 将 RQ1 的运行时工作区统一到 `research/rq1/`，并使文档、脚本和 CLI 默认值都引用该路径；`src/rq1` 仅表示源码包，不得与工作区路径混用。

#### Scenario: RQ1 defaults point to one workspace path
- **GIVEN** 用户运行 RQ1 CLI 或项目内的 RQ1 辅助脚本
- **WHEN** 未显式覆盖 cache 或 output 目录
- **THEN** 默认路径必须落在 `research/rq1/`
- **AND** README 与脚本示例必须使用相同的默认路径

### Requirement: Consolidate Non-Data Outputs Under `artifacts`
系统 MUST 将回测、选股、组合快照与研究报表等非市场数据类生成结果统一输出到 `artifacts/`，避免 `output/` 与 `reports/` 等多套并行目录长期并存。

#### Scenario: Backtest and selection outputs use the same artifact root
- **GIVEN** 用户使用默认参数运行选股与回测命令
- **WHEN** 系统保存结果文件
- **THEN** 结果必须写入 `artifacts/` 下的对应子目录
- **AND** 文档中的默认输出说明必须与该路径一致

### Requirement: Repository References Must Match Real Directories
系统 MUST 清理所有指向仓库中不存在目录的文档、配置和入口引用，确保 README、打包配置、测试路径和 CLI 行为与真实文件树一致。

#### Scenario: Missing directories are not advertised as available
- **GIVEN** 仓库中不存在某个被历史文档引用的目录（例如 `web/`）
- **WHEN** 用户查看 README、启动脚本、测试配置或 CLI 帮助
- **THEN** 这些位置不得继续把该目录描述为可用实现
- **AND** 若相关入口仍被保留，则其行为必须与当前仓库状态一致

