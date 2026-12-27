# 2026-11-24 数据同步、选股与逐股研究

研究完成核验时间：2026-11-24T16:58:15+00:00。本轮目标固定为2026-11-24。

0AMV活跃市值收盘 **1335.170**，较2026-11-23的1322.002变动 **+0.9961%**；当日状态为`bear/hold`。前日值仅作为涨跌基准。

市值快照5581条、7/7指数均覆盖目标日；扫描5859个代码，5576只正成交全部核验，5只停牌和278个历史/退市/换码代码逐只核实，普通可交易缺失0，两处失败清单为空。

完整门禁通过时间为2026-11-24T11:24:12+00:00，通过后才执行当日选股。未使用旧日期行情、候选或研究代替当日结果。

## 当日策略结果

| 策略 | 候选数 |
| --- | ---: |
| zhixing_b2_key_k | 0 |
| bbi_short_long | 0 |
| bbi_kdj | 1 |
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
    "latest_date": "2026-11-24",
    "latest_regime": "bear",
    "bull_start_threshold": 0.04,
    "bear_start_threshold": -0.023,
    "filtered_count": 9,
    "last_decisions": {
      "2026-11-24": {
        "date": "2026-11-24",
        "allowed": false,
        "regime": "bear",
        "source": "0amv",
        "source_date": "2026-11-24",
        "rule": "block_regimes=['bear']",
        "reason": "0AMV 红色层 bear 阻断新开仓。"
      }
    }
  }
}
```


合并去重后候选 **1只**。

[同步报告与逐只例外](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/run_report.md>)
[选股一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/selection_verification.json>)

## 候选清单

| 代码 | 名称 | 策略 | 计划止损价 | 展示盈亏比 |
| --- | --- | --- | ---: | ---: |
| 601156 | 东航物流 | 少妇战法稳定版 | 19.25 | 0.4540 |

每只候选重新委派子代理研究；下文区分公司产品直接提价、上游成本上涨、结构升级和供给紧张。盈亏比为CLI展示值。

## 601156 东航物流

[独立单股报告](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/docs/research/selection-20261124-601156.md>)

本轮技术信号（与基本面研究分开）：

```json
[
  {
    "code": "601156",
    "name": "东航物流",
    "strategy": "bbi_kdj",
    "date": "2026-11-24",
    "close": 19.33,
    "volume_lots": 71673.18,
    "single_stock_confirmed": true,
    "zhixing_uptrend_gate": {
      "passed": true,
      "white_above_yellow": true,
      "close_above_yellow": true,
      "close_price": 19.33,
      "white_line": 19.465836144146177,
      "yellow_line": 18.82442669172932,
      "price_above_white": false,
      "price_above_yellow": true,
      "history_rows": 1324,
      "metadata": {
        "enabled": true,
        "rule": "ZXDQ > ZXDKX and close > ZXDKX",
        "missing_data": "block"
      }
    },
    "factor_snapshots": {
      "b1_setup": {
        "passed": true,
        "close_price": 19.33,
        "low_price": 19.3,
        "bbi_value": 19.51666666666667,
        "bbi_direction": "flat",
        "bbi_distance_pct": -0.009564474807856715,
        "j_value": 10.980747384232146,
        "j_quantile": 10.867977780048724,
        "dif_value": 0.2978655034997537,
        "stop_price": 19.25,
        "target_price": 20.07,
        "reward_risk": 9.250000000000222,
        "range_ok": true,
        "bbi_ok": true,
        "bbi_flat_or_up": true,
        "near_bbi": true,
        "kdj_ok": true,
        "reward_risk_ok": true
      },
      "fill_pit_retest": {
        "passed": false,
        "close_price": 19.33,
        "target_peak_close": 18.07,
        "target_peak_oc_max": 18.66,
        "target_peak_date": "2026-10-12",
        "latest_peak_oc_max": 20.03,
        "latest_peak_date": "2026-11-05",
        "pit_low_close": 17.75,
        "pit_depth_pct": 0.05126760563380284,
        "target_distance_pct": 0.06972883231876037,
        "j_value": 10.980747384232146,
        "j_quantile": 13.290576599101982,
        "structure_ok": true,
        "price_near_target": false,
        "kdj_ok": true
      }
    },
    "rationale": [
      "BBI方向 flat，收盘价 19.33 距 BBI 19.52 为 -0.96%。",
      "KDJ J 值 10.98，硬门槛 13；历史分位参考 10.87。",
      "止损 19.25，目标前高 20.07，盈亏比 9.25。",
      "DIF 0.298 仅作趋势评分参考。"
    ]
  }
]
```

### 结论摘要

东航物流的主营是航空物流服务，收入由航空速运、地面综合服务和综合物流解决方案构成。2026 年前三季度营业收入 212.22 亿元，同比增长 23.03%，但主营业务毛利率降至 16.10%，同比下降 3.58 个百分点。增长主要来自航空速运和综合物流方案扩张，同时受到航油、运力和运营成本上升的挤压。

截至目标日，未查到公司对全部航空物流产品实施统一直接涨价的公告或价目表。公司披露了市场运价上升、时效差异定价和燃油附加费标准优化，这些属于市场价格环境、产品结构与附加费机制变化；航油价格上涨属于上游成本上涨，不能直接等同于公司产品全面涨价。

### 主营业务与收入构成

公司以“20 架全货机 + 833 个客机腹舱 + N 个外采运力”提供国内外航空物流服务，并配套货站操作、多式联运、仓储、跨境电商、冷链、定制化物流和同业供应链服务。2026 年前三季度主营业务收入中，航空速运 104.84 亿元、占 49.42%，地面综合服务 21.29 亿元、占 10.04%，综合物流解决方案 85.99 亿元、占 40.54%。

2026 年上半年，公司披露综合物流方案覆盖跨境电商、产地直达、同业项目供应链和定制化方案；定制化方案面向高科技、航空器材、新能源汽车、文旅文创和活体动物等细分场景。时效产品“极速达”“准时达”采用优先舱位、时效承诺和差异化定价，说明公司在做产品分层和服务升级。

### 涨价性质

- **公司产品直接涨价：** 未查到直接涨价证据。定期报告没有给出全品类统一调价的生效日期、幅度或 SKU 价目表。
- **上游原材料或零部件涨价：** 有直接证据。公司披露航油价格大幅上涨，2026 年上半年航油成本同比增长 91.88%；航油是航空物流的重要上游成本。
- **结构升级或服务定价：** 有直接证据。公司推广“极速达”“准时达”等时效产品，采用时效差异定价，并稳妥优化燃油附加费征收标准。这支持服务结构和附加费机制调整，不能推导为全线产品直接涨价。
- **供给紧张：** 公司披露全球航空运力局部受到扰动、市场呈现“高油价、高运价”，但未披露公司发生全面舱位短缺或无法满足客户需求的事实。供给偏紧更适合作为行业背景，不能作为公司层面的确定结论。

### 需求、供给、库存、产能与竞争

需求方面，2026 年上半年公司称高科技产品货运需求增长强劲，前三季度收入同比增长 23.03%；“极速达”“准时达”合计货量 1.22 万吨，经上海两场空空中转货量同比增长 46.8%，显示时效型和中转业务有一定动能。风险是航空物流需求与宏观经济、国际贸易政策和下游行业景气度相关，贸易壁垒或跨境政策变化可能压制货量。

供给与产能方面，公司拥有 20 架 B777 全货机、覆盖 21 个国际城市，并依托客机腹舱和外采运力扩大网络；浦东、虹桥等货站及温控、危险品、贵重品、活体动物和超限货物仓储形成作业能力。2026 年上半年新增全货机和智慧货站项目提升承载能力，但折旧、航油、起降费和机组成本同步增加，扩充运力会放大利润对油价和运价的敏感度。

库存方面，三季报披露存货主要是航材消耗件及库存商品；期末存货约 1,731.77 万元，低于上年末约 1,851.37 万元。库存绝对额不高，但航材的机型适配和周转仍需结合机队扩张、维修计划及减值政策观察，不能仅凭存货下降判断需求强弱。

竞争方面，公司面对其他航空物流企业以及铁路、公路和水路运输的替代竞争。主要壁垒来自上海枢纽节点、全货机与腹舱协同、货站和特种仓储资质、时效产品及跨境网络。客户覆盖大中型企业、货代、专业物流公司、头部跨境电商平台和多个行业客户，披露呈现多元客户结构；本次资料未见单一客户占比足以改变整体商业模式的证据，仍需持续关注大客户和关联方业务占比。

### 研究结论与不确定性

本轮资料支持的最稳妥解释是：航空货运需求和市场运价改善、航空速运与综合物流方案扩张、产品和附加费机制升级共同推动收入增长；航油价格上涨和扩充全货机带来的成本增加压低了毛利率。未查到公司全线直接涨价证据，也未查到公司层面全面供给中断证据。

主要不确定性包括：高运价能否持续、航油价格和国际贸易政策变化、扩充机队后的利用率与折旧压力、综合物流方案的盈利质量，以及时效产品和燃油附加费调整对客户留存和价格敏感度的影响。

### 主要来源

1. [2026 年第三季度报告（巨潮资讯）](https://static.cninfo.com.cn/finalpage/2026-10-31/1225647602.PDF)（披露：2026-10-31）
2. [2026 年半年度报告（巨潮资讯）](https://static.cninfo.com.cn/finalpage/2026-08-31/1225534371.PDF)（披露：2026-08-31）
3. [2025 年年度报告（巨潮资讯）](https://static.cninfo.com.cn/finalpage/2026-03-28/1225048375.PDF)（披露：2026-03-28）

## 验证范围

20项相关测试通过；本日脚本编译、行数、UTF-8无BOM、JSON、本地链接及选股CSV/JSON一致性均检查。市场数据核验覆盖当日和近期策略窗口，不声称全历史回测数据已清洁。未新增跨窗口或OOS收益验证。

[错误原因与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/execution_notes.md>)

保留用户已有改动，未提交、推送、发布或修改AGENTS、策略、原sync配置。

## 飞书追加通知

2条消息均经HTTP成功状态及飞书业务码0确认，按清单、理由顺序发送，股票集合与顺序完全一致。
[完整消息正文](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/feishu_messages.json>)
[脱敏发送回执](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/feishu_receipts.json>)
[通知独立核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261124/notification_verification.json>)
