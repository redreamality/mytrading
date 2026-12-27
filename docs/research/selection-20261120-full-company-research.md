# 2026-11-20 数据同步、选股与逐股研究

研究完成核验时间：2026-11-20T10:09:36+00:00。本轮目标固定为2026-11-20。

0AMV活跃市值收盘 **1275.603**，较2026-11-19的1326.091变动 **-3.8073%**；当日状态为`bear/bear_start`。前日值仅作为涨跌基准。

市值快照5580条、7/7指数均覆盖目标日；扫描5858个代码，5572只正成交全部核验，8只停牌和278个历史/退市/换码代码逐只核实，普通可交易缺失0，两处失败清单为空。

完整门禁通过时间为2026-11-20T09:46:58+00:00，通过后才执行当日选股。未使用旧日期行情、候选或研究代替当日结果。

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
    "latest_date": "2026-11-20",
    "latest_regime": "bear",
    "bull_start_threshold": 0.04,
    "bear_start_threshold": -0.023,
    "filtered_count": 8,
    "last_decisions": {
      "2026-11-20": {
        "date": "2026-11-20",
        "allowed": false,
        "regime": "bear",
        "source": "0amv",
        "source_date": "2026-11-20",
        "rule": "block_regimes=['bear']",
        "reason": "0AMV 红色层 bear 阻断新开仓。"
      }
    }
  }
}
```


合并去重后候选 **1只**。

[同步报告与逐只例外](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/run_report.md>)
[选股一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/selection_verification.json>)

## 候选清单

| 代码 | 名称 | 策略 | 计划止损价 | 展示盈亏比 |
| --- | --- | --- | ---: | ---: |
| 000513 | 丽珠集团 | 少妇战法稳定版 | 30.69 | 0.2932 |

每只候选重新委派子代理研究；下文区分公司产品直接提价、上游成本上涨、结构升级和供给紧张。盈亏比为CLI展示值。

## 000513 丽珠集团

[独立单股报告](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/docs/research/selection-20261120-000513.md>)

本轮技术信号（与基本面研究分开）：

```json
[
  {
    "code": "000513",
    "name": "丽珠集团",
    "strategy": "bbi_kdj",
    "date": "2026-11-20",
    "close": 30.85,
    "volume_lots": 87771.0,
    "single_stock_confirmed": true,
    "zhixing_uptrend_gate": {
      "passed": true,
      "white_above_yellow": true,
      "close_above_yellow": true,
      "close_price": 30.85,
      "white_line": 30.656642647687885,
      "yellow_line": 29.34978226817043,
      "price_above_white": true,
      "price_above_yellow": true,
      "history_rows": 1912,
      "metadata": {
        "enabled": true,
        "rule": "ZXDQ > ZXDKX and close > ZXDKX",
        "missing_data": "block"
      }
    },
    "factor_snapshots": {
      "b1_setup": {
        "passed": true,
        "close_price": 30.85,
        "low_price": 30.74,
        "bbi_value": 31.034270833333334,
        "bbi_direction": "flat",
        "bbi_distance_pct": -0.005937656287236193,
        "j_value": 8.083446390037437,
        "j_quantile": -6.779322692553489,
        "dif_value": 0.9313604662240031,
        "stop_price": 30.689999999999998,
        "target_price": 32.36,
        "reward_risk": 9.437499999999769,
        "range_ok": true,
        "bbi_ok": true,
        "bbi_flat_or_up": true,
        "near_bbi": true,
        "kdj_ok": true,
        "reward_risk_ok": true
      },
      "fill_pit_retest": {
        "passed": false,
        "close_price": 30.85,
        "target_peak_close": 28.4,
        "target_peak_oc_max": 28.4,
        "target_peak_date": "2026-10-26",
        "latest_peak_oc_max": 31.99,
        "latest_peak_date": "2026-11-18",
        "pit_low_close": 27.64,
        "pit_depth_pct": 0.02749638205499272,
        "target_distance_pct": 0.08626760563380298,
        "j_value": 8.083446390037437,
        "j_quantile": -4.5807638500144545,
        "structure_ok": true,
        "price_near_target": false,
        "kdj_ok": false
      }
    },
    "rationale": [
      "BBI方向 flat，收盘价 30.85 距 BBI 31.03 为 -0.59%。",
      "KDJ J 值 8.08，硬门槛 13；历史分位参考 -6.78。",
      "止损 30.69，目标前高 32.36，盈亏比 9.44。",
      "DIF 0.931 仅作趋势评分参考。"
    ]
  }
]
```

研究时点：2026-11-20。只使用该日及以前已公开的一手资料；金额除特别说明外为人民币亿元，同比均对上年同期。页码为从 1 开始的物理 PDF 页，不是页脚印刷页码。本报告不构成买入建议。

### 一、主营业务、收入构成与核心产品

公司从事医药研发、生产及销售，覆盖化学制剂、原料药及中间体、中药制剂、生物制品、诊断试剂与设备。主要治疗领域包括消化道、精神神经、GnRH/辅助生殖等；现有品种包括艾普拉唑系列、亮丙瑞林微球、尿促性素、氟伏沙明片、阿立哌唑微球等。[S2，12 页]

2025 年收入 120.20 亿元，其中化学制剂 62.22 亿元、原料药及中间体 31.17 亿元，是主要收入来源。[S1，18 页]

| 2026 年上半年板块 | 收入（亿元） | 收入占比 | 收入同比 |
| --- | ---: | ---: | ---: |
| 化学制剂 | 24.42 | 48.84% | -25.33% |
| 原料药及中间体 | 16.11 | 32.22% | -3.04% |
| 中药制剂 | 5.21 | 10.42% | -34.83% |
| 生物制品 | 0.94 | 1.89% | -0.47% |
| 诊断试剂及设备 | 2.70 | 5.40% | -27.78% |
| 其他 | 0.61 | 1.23% | -14.70% |
| 合计 | 50.00 | 100.00% | -20.28% |

来源：[S2，24-25 页]。化学制剂占比按四类子产品收入加总后除以总收入计算；金额四舍五入可能造成尾差。

最新财务期为 2026 年前三季度：收入 73.19 亿元，同比 -19.71%；归母净利润 12.88 亿元，同比 -26.57%；扣非归母净利润 12.60 亿元，同比 -26.38%；经营净现金流 24.92 亿元，同比 -1.33%。第三季度单季收入 23.20 亿元，同比仍下降 18.44%，不能把环比改善等同同比增长。[S3，2 页；三季报未经审计]

### 二、涨价性质核查

**未查到直接涨价证据。** 在本次查阅的五份资料中，未找到公司对同一 SKU 的明确提价通知、前后出厂价或合同提价幅度。

| 性质 | 截至研究日的证据与判断 |
| --- | --- |
| 公司产品直接涨价 | 最新投关把前三季度业绩压力归因于集采降价和医保谈判价格调整。化学制剂存量品种仍在消化价格压力，不能据此建立提价逻辑。[S4，1 页] |
| 上游成本上涨 | 2025 年材料费用 18.64 亿元，同比 -15.13%；这是费用总额，不能当作原料单位价格。中报描述采购降本和保供稳价，没有给出可验证的原材料普涨幅度。[S1，19 页；S2，18 页] |
| 结构升级 | 三个月亮丙瑞林属于新剂型；公司表示将综合治疗成本、竞品价格、医保与患者可及性制定竞争性价格。新剂型或新品占比提升不等于原有同 SKU 提价。[S4，13-14 页] |
| 供给紧张 | 年报、中报和最新投关未提供缺货、交期显著延长、订单积压或产能满负荷的直接数据；不能仅凭扩产项目认定供不应求。[S1，19 页；S2，18 页；S4，3、9-10 页] |

### 三、需求、供给、库存、产能与竞争

**需求。** 公司称 2026 年一季度国内流感及呼吸道疾病发病率较上年同期回落，抗病毒颗粒及相关诊断产品收入随之下滑；这是公司对需求的解释，没有披露对应销量或患者量。[S2，12 页] 前三季度原料药及中间体收入 23.51 亿元，同比 -1.67%，诊断试剂及设备收入 3.86 亿元，呼吸道产品需求回落仍有影响。[S4，5-6 页]

**供给与产能。** 中报称正在推进阿立哌唑微球生产线扩建、达巴万星扩产及万古霉素扩产改造，未披露统一的年设计产能或利用率。10 月投关称印尼工厂主体基本完成，后续仍需工艺验证、稳定性测试；这些是建设及产业化准备，不能当作已经实现的新增商业产量。年报说明各产品计量单位不同，无法折成统一数量比较。[S2，18 页；S4，9-10 页；S1，19 页]

**库存。** 2026-09-30 合并存货账面额 17.7832 亿元，2025 年末为 15.6121 亿元，较年初增加 **13.91%**，计算为 `(1,778,322,090.88 / 1,561,207,468.12 - 1) × 100`。这是会计金额，不是库存实物数量、渠道库存或库存天数；披露不足以判定涨价囤货或滞销。越南 IMP 5 月起并表，也限制了对账面增幅作单一经营归因。[S3，6 页；S4，9 页]

**竞争。** 中报指出同靶点创新药、生物类似药上市加快，存在渠道壁垒、竞品价格挤压和医院准入难度。当前材料没有可独立验证的全产品市场份额排名。[S2，35 页] 10 月 28 日公告称完带汤颗粒为国内首家获批上市，但同时明确预计不会对近期经营业绩产生重大影响；获批不等于已经形成可观销售。[S5，2 页]

**客户集中度。** 2025 年前五客户销售额合计 10.0937 亿元，年报原表列占年度销售总额 **8.48%**，最大客户占 **2.03%**；客户以“第一名”等匿名披露。这里沿用原表口径，其占比与直接用合并收入作分母的比值存在差异，分母口径有待澄清。中报前五应收账款占比为 12.54%，这是应收集中度，不能替代销售集中度；所查中报、三季报与最新投关未披露更新的前五销售客户占比。[S1，19 页；S2，105 页；S3；S4]

### 四、简短结论与主要不确定性

现有证据指向“存量品种降价承压，新品及海外业务接续”，不足以确认“直接提价或供给短缺推动的景气上行”。前三季度业绩仍同比下滑、存货账面额较年初上升，与已经兑现的量价齐升叙事不相符。[S3，2、6 页；S4，1 页]

后续应关注集采降价后的销量恢复、新品挂网及医院准入形成实际销售的速度，以及海外整合和产能验证。前三季度境外收入 16.94 亿元、同比 +14.78%，但包含 IMP 自 5 月起并表带来的约 2.3 亿元收入影响，不能全当原有业务的内生增长；新药获批、产能准备和管理层增长规划均不等于已实现收益。[S4，3、9-12 页；S5，2 页]

披露缺口包括同 SKU 价格序列、产品实物产销量及库存量、分产品产能利用率、当前销售客户集中度和跨窗口可重复的需求改善。客户占比统计分母也需进一步澄清。以上缺口限制了本次基本面判断的强度。[S1，19 页；S2；S3；S4]

### 五、技术信号与基本面分开记录

主流程给定的 2026-11-20 技术结果为 `bbi_kdj`，计划止损 30.69 元，CSV 展示盈亏比 0.2932，市值 273.92 亿元。这些数字仅用于对应当日技术候选记录，不是本报告基本面筛选依据，也不能证明公司存在提价或供需缺口；本节不把技术信号转为买入建议。

### 六、一手来源与复核记录

本轮通过巨潮公告及投关索引查询至 2026-11-20，采用以下五份原件。已核对定期报告索引，未见目标日以前更新的更正替换版。最新投资者关系记录为 2026-10-26 活动、2026-10-27 披露；不使用目标日后的披露或业绩兑现情况。

- [S1：2025 年年度报告，2026-03-25 披露](https://static.cninfo.com.cn/finalpage/2026-03-25/1225029104.pdf)，207 页；重点物理页 11、18-20。
- [S2：2026 年半年度报告，2026-08-22 披露](https://static.cninfo.com.cn/finalpage/2026-08-22/1225490312.PDF)，173 页；重点物理页 12、18、24-25、35、105。
- [S3：2026 年三季度报告，2026-10-24 披露](https://static.cninfo.com.cn/finalpage/2026-10-24/1225618202.PDF)，10 页；重点物理页 2、6、8。
- [S4：2026 年 10 月 26 日投资者关系活动记录表，2026-10-27 披露](https://static.cninfo.com.cn/finalpage/2026-10-27/1225627478.PDF)，21 页；重点物理页 1、3、5-6、9-14。
- [S5：关于获得药品注册证书的公告，2026-10-28 披露](https://static.cninfo.com.cn/finalpage/2026-10-28/1225628633.PDF)，3 页；重点物理页 1-2。

原件、逐页文本、SHA256、连续原文摘录和计算式均保存于[证据 JSON](C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/research_000513/evidence.json)所列路径。关键完整页已用 Poppler 渲染并逐张目视核验，[完整页图目录](C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/research_000513/rendered)可供复查；文档与 JSON 均为 UTF-8 无 BOM。此次只形成研究文档及审计材料，未修改市场数据或生产策略。

## 验证范围

20项相关测试通过；本日脚本编译、行数、UTF-8无BOM、JSON、本地链接及选股CSV/JSON一致性均检查。市场数据核验覆盖当日和近期策略窗口，不声称全历史回测数据已清洁。未新增跨窗口或OOS收益验证。

[错误原因与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/execution_notes.md>)

保留用户已有改动，未提交、推送、发布或修改AGENTS、策略、原sync配置。

## 飞书追加通知

2条消息均经HTTP成功状态及飞书业务码0确认，按清单、理由顺序发送，股票集合与顺序完全一致。
[完整消息正文](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/feishu_messages.json>)
[脱敏发送回执](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/feishu_receipts.json>)
[通知独立核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261120/notification_verification.json>)
