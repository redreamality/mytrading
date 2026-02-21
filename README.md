# mytrading

个人股票交易研究工具，提供技术指标计算、选股策略和回测功能。

## 快速开始

```bash
# 安装依赖
uv sync

# 同步数据
uv run python -m mytrading data sync

# 选股
uv run python -m mytrading select --strategy bbi_kdj

# 回测
uv run python -m mytrading backtest --strategy bbi_kdj --start 2024-01-01 --end 2024-06-30
```

## 文档

详细文档见 [docs/](docs/index.md)：

- [技术指标库](docs/indicators.md) - RSV、KDJ、BBI、MACD 等
- [选股策略](docs/strategies.md) - 6 种选股策略详解
- [回测系统](docs/backtest.md) - 策略回测与绩效评估
- [CLI 命令](docs/cli.md) - 命令行接口参考

## Web UI

项目提供基于 React + Ant Design 的 Web 管理界面：

```bash
# 一键启动（推荐，前端需先构建）
cd web/frontend && pnpm install && pnpm build
uv run python -m mytrading web          # 默认 http://127.0.0.1:18066，自动打开浏览器
uv run python -m mytrading web --no-open # 不自动打开浏览器
uv run python -m mytrading web --port 8080 # 指定端口

# 开发模式（前后端分别启动，支持热重载）
cd web/backend && uv run uvicorn web.backend.main:create_app --factory --reload
cd web/frontend && pnpm install && pnpm dev
```

主要页面：

- **仪表板** - 数据状态概览、策略列表、最近选股/回测
- **选股** - 在线执行选股策略，查看历史记录
- **回测** - 策略回测（含高级参数覆盖、实时进度、结果保存、历史记录管理、结果详情展示、多结果对比）
- **策略配置** - 以卡片形式展示所有策略及其参数和启用状态，支持参数校验和任务运行提示
- **数据管理** - 6 种数据类型的同步状态查看、实时同步进度（阶段+已耗时）、同步失败原因展示、页面重新打开后恢复同步状态、同步期间自动禁用选股/回测操作

### API 端点

| 端点 | 说明 |
|------|------|
| `GET /api/dashboard/overview` | 仪表板概览 |
| `GET /api/strategies` | 策略配置列表 |
| `GET /api/strategies/{name}/schema` | 策略参数 schema |
| `PUT /api/strategies/{name}` | 保存策略配置（enabled/params） |
| `POST /api/backtest/run` | 提交回测任务 |
| `GET /api/backtest/status/{task_id}` | SSE 回测状态推送 |
| `GET /api/backtest/history` | 回测历史记录列表（支持筛选/排序） |
| `GET /api/backtest/{result_id}/result` | 回测结果详情（指标、交易、权益曲线） |
| `DELETE /api/backtest/{result_id}` | 删除回测记录 |
| `POST /api/backtest/compare` | 多回测结果对比（权益曲线+指标） |
| `POST /api/selection/run` | 执行选股 |
| `GET /api/data/status` | 数据同步状态 |
| `POST /api/data/sync` | 触发全量数据同步 |
| `GET /api/data/sync-status` | 获取同步进度详情（阶段、已耗时、错误信息） |

## 数据目录

数据默认存储在 `data/`（已 gitignore），可通过 `MYTRADING_DATA_ROOT` 环境变量或 `--data-root` 参数指定。

## RQ1 研究

RQ1 研究流水线详见 `RQ1/README.md`。
