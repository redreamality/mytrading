# 2026-11-25 数据同步、选股与逐股研究

研究完成核验时间：2026-11-25T11:48:21+00:00。本轮目标固定为2026-11-25。

0AMV活跃市值收盘 **1277.577**，较2026-11-24的1335.170变动 **-4.3135%**；当日状态为`bear/bear_start`。前日值仅作为涨跌基准。

市值快照5581条、7/7指数均覆盖目标日；扫描5859个代码，5573只正成交全部核验，8只停牌和278个历史/退市/换码代码逐只核实，普通可交易缺失0，两处失败清单为空。

完整门禁通过时间为2026-11-25T10:44:10+00:00，通过后才执行当日选股。未使用旧日期行情、候选或研究代替当日结果。

## 当日策略结果

| 策略 | 候选数 |
| --- | ---: |
| zhixing_b2_key_k | 0 |
| bbi_short_long | 0 |
| bbi_kdj | 0 |
| bbi_kdj_line_lifecycle | 0 |

`zhixing_b2_key_k`执行元数据：

```json
{
  "zhixing_uptrend_gate": {
    "enabled": true,
    "rule": "ZXDQ > ZXDKX and close > ZXDKX",
    "missing_data": "block"
  }
}
```


`bbi_short_long`执行元数据：

```json
{
  "zhixing_uptrend_gate": {
    "enabled": true,
    "rule": "ZXDQ > ZXDKX and close > ZXDKX",
    "missing_data": "block"
  }
}
```


`bbi_kdj`执行元数据：

```json
{
  "zhixing_uptrend_gate": {
    "enabled": true,
    "rule": "ZXDQ > ZXDKX and close > ZXDKX",
    "missing_data": "block"
  }
}
```


`bbi_kdj_line_lifecycle`执行元数据：

```json
{
  "zhixing_uptrend_gate": {
    "enabled": true,
    "rule": "ZXDQ > ZXDKX and close > ZXDKX",
    "missing_data": "block"
  },
  "red_layer_gate": {
    "enabled": true,
    "source": "0amv",
    "block_regimes": [
      "bear"
    ],
    "missing_data": "allow",
    "latest_date": "2026-11-25",
    "latest_regime": "bear",
    "bull_start_threshold": 0.04,
    "bear_start_threshold": -0.023,
    "filtered_count": 12,
    "last_decisions": {
      "2026-11-25": {
        "date": "2026-11-25",
        "allowed": false,
        "regime": "bear",
        "source": "0amv",
        "source_date": "2026-11-25",
        "rule": "block_regimes=['bear']",
        "reason": "0AMV 红色层 bear 阻断新开仓。"
      }
    }
  }
}
```


合并去重后候选 **0只**。

[同步报告与逐只例外](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261125/run_report.md>)
[选股一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261125/selection_verification.json>)

本日无最终候选，因此未委派单股研究，也未引用旧日个股报告。

## 验证范围

20项相关测试通过；本日脚本编译、行数、UTF-8无BOM、JSON、本地链接及选股CSV/JSON一致性均检查。市场数据核验覆盖当日和近期策略窗口，不声称全历史回测数据已清洁。未新增跨窗口或OOS收益验证。

[错误原因与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261125/execution_notes.md>)

保留用户已有改动，未提交、推送、发布或修改AGENTS、策略、原sync配置。
