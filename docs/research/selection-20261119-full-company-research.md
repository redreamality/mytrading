# 2026-11-19 数据同步、选股与逐股研究

研究完成核验时间：2026-11-19T10:17:12+00:00。本轮目标固定为2026-11-19。

0AMV活跃市值收盘 **1326.091**，较2026-11-18的1358.529变动 **-2.3877%**；当日状态为`bear/bear_start`。前日值仅作为涨跌基准。

市值快照5580条、7/7指数均覆盖目标日；扫描5858个代码，5573只正成交全部核验，7只停牌和278个历史/退市/换码代码逐只核实，普通可交易缺失0，两处失败清单为空。

完整门禁通过时间为2026-11-19T09:53:39+00:00，通过后才执行当日选股。未使用旧日期行情、候选或研究代替当日结果。

## 当日策略结果

| 策略 | 候选数 |
| --- | ---: |
| zhixing_b2_key_k | 0 |
| bbi_short_long | 0 |
| bbi_kdj | 2 |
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
    "latest_date": "2026-11-19",
    "latest_regime": "bear",
    "bull_start_threshold": 0.04,
    "bear_start_threshold": -0.023,
    "filtered_count": 18,
    "last_decisions": {
      "2026-11-19": {
        "date": "2026-11-19",
        "allowed": false,
        "regime": "bear",
        "source": "0amv",
        "source_date": "2026-11-19",
        "rule": "block_regimes=['bear']",
        "reason": "0AMV 红色层 bear 阻断新开仓。"
      }
    }
  }
}
```


合并去重后候选 **2只**。

[同步报告与逐只例外](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/run_report.md>)
[选股一致性核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/selection_verification.json>)

## 候选清单

| 代码 | 名称 | 策略 | 计划止损价 | 展示盈亏比 |
| --- | --- | --- | ---: | ---: |
| 002773 | 康弘药业 | 少妇战法稳定版 | 21.47 | 0.9907 |
| 300529 | 健帆生物 | 少妇战法稳定版 | 19.26 | 0.2951 |

每只候选重新委派子代理研究；下文区分公司产品直接提价、上游成本上涨、结构升级和供给紧张。盈亏比为CLI展示值。

## 002773 康弘药业

[独立单股报告](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/docs/research/selection-20261119-002773.md>)

本轮技术信号（与基本面研究分开）：

```json
[
  {
    "code": "002773",
    "name": "康弘药业",
    "strategy": "bbi_kdj",
    "date": "2026-11-19",
    "close": 21.81,
    "volume_lots": 80696.0,
    "single_stock_confirmed": true,
    "factor_snapshots": {
      "b1_setup": {
        "passed": true,
        "close_price": 21.81,
        "low_price": 21.52,
        "bbi_value": 22.004687500000003,
        "bbi_direction": "flat",
        "bbi_distance_pct": -0.008847546687495766,
        "j_value": -1.1033314972023476,
        "j_quantile": -5.512455352843837,
        "dif_value": 0.6298033989728538,
        "stop_price": 21.47,
        "target_price": 24.99,
        "reward_risk": 9.35294117647059,
        "range_ok": true,
        "bbi_ok": true,
        "bbi_flat_or_up": true,
        "near_bbi": true,
        "kdj_ok": true,
        "reward_risk_ok": true
      },
      "fill_pit_retest": {
        "passed": false,
        "close_price": 21.81,
        "target_peak_close": 22.35,
        "target_peak_oc_max": 22.35,
        "target_peak_date": "2026-09-29",
        "latest_peak_oc_max": 24.25,
        "latest_peak_date": "2026-11-09",
        "pit_low_close": 18.8,
        "pit_depth_pct": 0.18882978723404253,
        "target_distance_pct": -0.024161073825503476,
        "j_value": -1.1033314972023476,
        "j_quantile": -4.065458937277514,
        "structure_ok": true,
        "price_near_target": true,
        "kdj_ok": false
      }
    },
    "rationale": [
      "BBI方向 flat，收盘价 21.81 距 BBI 22.00 为 -0.88%。",
      "KDJ J 值 -1.10，硬门槛 13；历史分位参考 -5.51。",
      "止损 21.47，目标前高 24.99，盈亏比 9.35。",
      "DIF 0.630 仅作趋势评分参考。"
    ]
  }
]
```

本报告为2026-11-19本轮选股后的单股基本面核查，资料截止同日；不沿用前一交易日结论。技术入选指标由本轮主报告另行列示，本报告中的医保、注册和研发事件不等于技术触发条件，也不构成买入建议。

**研究结论：**公司以眼科、精神神经和慢病药物为主要产品方向，生物药仍是收入核心，但2026年前三季度营收、归母净利和生物药收入均同比下滑。已披露的新品、适应症和医保进展提供后续需求观察点，尚不能证明业绩拐点；**未查到直接涨价证据**。[S1，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF) [S4，PDF第2-3页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF) [S5，PDF第1-2页](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF)

### 1. 主营业务、收入构成与核心产品

主营业务是药品及医疗器械的研发、生产与销售，药品涵盖生物制品、中成药和化学药，器械主要面向眼科。核心产品线包括：[S2，PDF第9页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF)

- 眼科：康柏西普眼用注射液，利非司特、普拉洛芬滴眼液等。
- 精神神经：舒肝解郁胶囊、盐酸文拉法辛缓释片、阿立哌唑系列、草酸艾司西酞普兰系列等。
- 慢病及其他：松龄血脉康胶囊、渴络欣胶囊、胆舒胶囊、一清胶囊，以及莫沙必利等产品。

2026年1-9月收入结构如下，金额由三季报“万元”换算为“亿元”，未将生物药收入直接等同于单一品种康柏西普的收入：[S1，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF)

| 产品分类 | 收入（亿元） | 占营业收入 | 同比 |
| --- | ---: | ---: | ---: |
| 生物药 | 16.5020 | 52.03% | -19.11% |
| 中成药 | 10.2570 | 32.34% | -9.87% |
| 化学药 | 4.8472 | 15.28% | +9.91% |

公司前三季度总收入31.7158亿元，同比-12.48%；归母净利润7.8406亿元，同比-24.09%。第三季度单季收入9.9242亿元，同比-15.19%，收入增速尚未显示恢复。[S1，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF)

### 2. 涨价性质与价格证据

**公司产品直接涨价：未查到直接涨价证据。**本次重新读取2026年三季报、半年报、2025年报、9月投关及11月最新相关公告，并检索2026年至目标日公司公告索引；未找到可核对的产品提价通知、提价生效日或同规格前后成交价。此结论限定于已查公开资料，不表示断言公司所有交易价格均未变化。

**医保准入及支付标准：**11月16日公告利非司特滴眼液纳入《2026年药品目录》，医保支付标准为4.90元/支，规格为5%（0.2ml:10mg），协议有效期为2027年1月1日至2028年12月31日。该支付标准没有给出同规格可比的前价，不能认定为涨价，也不能直接当作公司出厂成交价。[S5，PDF第1页](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF)

目录要到**2027年1月1日**才开始执行，公司同时说明地区及医院实施尚需时间、当期业绩影响暂不能准确估计。因此该项属于未来医保可及性改善线索，不能作为2026-11-19已经兑现的增量销售证据。[S5，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF)

**上游成本波动：**半年报明确，公司按市场价格采购盐酸文拉法辛原料药、松叶、葛根、黄连等，承受价格波动风险；没有在该披露中量化本轮原料涨价幅度。上游成本风险不等于公司成品药获得提价收益。[S2，PDF第122页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF)

**结构升级与供给紧张：**高剂量康柏西普KH902-R10在9月投关时仍为临床III期，公司“力争2028年获批上市”，属于研发目标，不能写成已商业化的高价新品。已查资料也未提供缺货、限产、满负荷或订单供不应求的直接数据。[S4，PDF第3页、第5页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF)

上半年生物药收入同比-18.13%，营业成本同比+5.79%，毛利率为93.71%、同比下降1.43个百分点。这只能确认该业务收入和毛利承压，无法据此拆分销量、净售价或产品结构各自贡献。[S2，PDF第20页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF)

### 3. 需求、供给、库存、产能与竞争

**需求：**既有眼科产品存在适应症扩展。9月11日投关确认，康柏西普新增早产儿视网膜病变（ROP）和AP-ROP适应症，为第五项获批适应症；公司仍提示具体销售受政策与市场环境影响，没有在该记录中给出可验证的销售增量目标。[S4，PDF第1-2页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF)

利非司特医保准入是后续需求观察点，但执行日在2027年；截至本轮，已经披露的硬数据仍是前三季度生物药收入下降19.11%。患者覆盖扩大与销售已经增长需要分别判断。[S1，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF) [S5，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF)

**供给与产能：**2025年医药制造业实物销量29.7318亿单位、同比+7.69%，产量29.7985亿单位、同比+7.61%，期末库存量2.1434亿单位、同比+1.89%。原表单位混合“粒、片、支、瓶、袋”，不能用合计数量计算单品价格、单品渗透率或康柏西普产能利用率；也不能把2025年数量当作2026年新增订单。[S3，PDF第24页](https://static.cninfo.com.cn/finalpage/2026-04-23/1225154285.PDF)

9月投关描述了在产能布局上提升技术准备和扩产的方向，但没有给出各产品设计产能、实际产能利用率、排产或未交付订单数据。本轮无法证明产能瓶颈，也无法据此确认供给过剩。[S4，PDF第5页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF)

**库存：**2026年9月末合并存货账面价值4.1319亿元，年初为4.0705亿元，计算得到较年初+1.51%，这是余额比较，**不是同比**。存货覆盖原材料、在产品、库存商品等，不能把总存货变化直接解释为终端需求、渠道库存或康柏西普单品库存变化。[S1，PDF第6页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF) [S2，PDF第88页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF)

**竞争与议价：**半年报列示集采、价格治理、竞争加剧和医保控费带来的市场准入及销售价格下降风险。已有产品和适应症有助于扩展治疗覆盖，但本轮未取得可验证的2026年眼科抗VEGF市场份额或竞争品替代比例；不据此宣称公司份额提升或定价权增强。[S2，PDF第22页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF) [S4，PDF第2-3页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF)

**客户集中度：**已查到的完整年度口径是2025年，经销收入占99.90%，前五名客户销售占14.61%，最大客户占3.54%；客户以匿名序号披露。该口径反映公司销售端客户，并非医院或患者集中度，不能外推为2026年最新比例。[S3，PDF第24页、第26页](https://static.cninfo.com.cn/finalpage/2026-04-23/1225154285.PDF)

2025年前五名供应商采购占21.15%。该年度比例可以描述披露时点的采购集中度，但不能替代本轮缺货核查，也未揭示关键生物制品原料是否依赖单一来源。[S3，PDF第26页](https://static.cninfo.com.cn/finalpage/2026-04-23/1225154285.PDF)

### 4. 简短结论与主要不确定性

本轮研究支持将康弘药业列为“技术信号命中后继续观察基本面”的候选：产品组合覆盖眼科、精神神经和慢病，适应症扩展和未来医保执行存在可追踪节点；当前财报尚未证实增长修复，更没有直接产品提价证据。[S1，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF) [S2，PDF第9页](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF) [S4，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF) [S5，PDF第2页](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF)

**目标日新增事项：**11月19日公告子公司KHN923注射液获准开展阿尔茨海默病临床试验，属于治疗用生物制品1类的研发进展。它不是上市许可、销售订单或收入兑现；公司明确提示研发、临床试验和审批结果与时间存在不确定性。[S6，PDF第1-2页](https://static.cninfo.com.cn/finalpage/2026-11-19/1225678617.PDF)

主要不确定性包括：

- 生物药收入收缩源于销量、价格、渠道或竞争的具体贡献，公开分项不足。
- ROP适应症推广和2027年利非司特医保落地能否带来可持续销量及利润增长。
- 集采、医保控费及竞品变化对销售净价和毛利的影响。
- 研发项目的疗效、安全性、审批和商业化时间；研发目标不等于承诺。
- 各品种产能利用率、渠道库存和2026年客户集中度尚缺公开量化数据。

前三季度经营活动现金流量净额8.1187亿元，同比下降42.35%，公司解释涉及销售商品收到的现金减少及税费支付增加，仍应关注回款与盈利质量，不能只依据入选技术信号判断经营修复。[S1，PDF第4页](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF)

### 5. 一手来源与复核口径

以下均为本轮实际取得并核验证券代码、文件标题及日期的一手原件，共6个链接。披露日与PDF落款日分别记录；本报告页码统一使用从1开始的PDF物理页码，半年报及年报与印刷页码相差1页。

| 编号 | 披露日期 | 原件 | 本次重点 |
| --- | --- | --- | --- |
| S1 | 2026-10-28 | [2026年三季度报告](https://static.cninfo.com.cn/finalpage/2026-10-28/1225627682.PDF) | 收入结构、利润、存货和回款 |
| S2 | 2026-08-26 | [2026年半年度报告](https://static.cninfo.com.cn/finalpage/2026-08-26/1225502871.PDF) | 产品、毛利、原料及价格风险 |
| S3 | 2026-04-23 | [2025年年度报告](https://static.cninfo.com.cn/finalpage/2026-04-23/1225154285.PDF) | 历史产销、经销及客户集中度 |
| S4 | 2026-09-11 | [投资者关系活动记录表，编号2026-004](https://static.cninfo.com.cn/finalpage/2026-09-11/1225560815.PDF) | ROP适应症、高剂量管线及产能口径 |
| S5 | 2026-11-16 | [利非司特滴眼液纳入医保目录公告](https://static.cninfo.com.cn/finalpage/2026-11-16/1225672382.PDF) | 支付标准及2027年执行时间 |
| S6 | 2026-11-19 | [子公司收到药物临床试验批准通知书公告](https://static.cninfo.com.cn/finalpage/2026-11-19/1225678617.PDF) | KHN923仅获临床批准 |

本股[证据包](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/research_002773/evidence.json>)含6份原件、逐页提取文本、SHA-256、22条连续原文证据、存货变动算式及16张完整关键页图；未查到直接提价证据不是对所有未披露合同价格的断言。

## 300529 健帆生物

[独立单股报告](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/docs/research/selection-20261119-300529.md>)

本轮技术信号（与基本面研究分开）：

```json
[
  {
    "code": "300529",
    "name": "健帆生物",
    "strategy": "bbi_kdj",
    "date": "2026-11-19",
    "close": 19.31,
    "volume_lots": 74670.0,
    "single_stock_confirmed": true,
    "factor_snapshots": {
      "b1_setup": {
        "passed": true,
        "close_price": 19.31,
        "low_price": 19.31,
        "bbi_value": 19.393854166666667,
        "bbi_direction": "flat",
        "bbi_distance_pct": -0.004323749469602234,
        "j_value": 10.452850506500823,
        "j_quantile": 9.895385897224383,
        "dif_value": 1.0404377896911186,
        "stop_price": 19.259999999999998,
        "target_price": 20.7,
        "reward_risk": 27.799999999999617,
        "range_ok": true,
        "bbi_ok": true,
        "bbi_flat_or_up": true,
        "near_bbi": true,
        "kdj_ok": true,
        "reward_risk_ok": true
      },
      "fill_pit_retest": {
        "passed": false,
        "close_price": 19.31,
        "target_peak_close": null,
        "target_peak_oc_max": null,
        "target_peak_date": "",
        "latest_peak_oc_max": null,
        "latest_peak_date": "",
        "pit_low_close": null,
        "pit_depth_pct": null,
        "target_distance_pct": null,
        "j_value": null,
        "j_quantile": null,
        "structure_ok": false,
        "price_near_target": false,
        "kdj_ok": false
      }
    },
    "rationale": [
      "BBI方向 flat，收盘价 19.31 距 BBI 19.39 为 -0.43%。",
      "KDJ J 值 10.45，硬门槛 13；历史分位参考 9.90。",
      "止损 19.26，目标前高 20.70，盈亏比 27.80。",
      "DIF 1.040 仅作趋势评分参考。"
    ]
  }
]
```

目标交易日：2026-11-19。信息截止：2026-11-19；只使用此前已公开资料。
本报告是当日技术候选的独立基本面核验，不构成买入建议。财务、产销数据均注明实际所属期间，不冒充目标日经营实况。
来源页码均指 PDF 物理页，从 1 开始计数。

### 1. 主营业务、收入构成与核心产品

公司研发、生产和销售血液净化耗材及设备，覆盖肾病、肝病、自身免疫性疾病及急危重症。
核心是 HA、KHA、PHA 系列一次性使用血液灌流器，另有胆红素吸附器、DNA 免疫吸附柱、细胞因子吸附柱、透析粉液、管路及净化设备。
KHA 用于维持期血液透析患者清除中大分子毒素；PHA 还针对蛋白结合毒素。以上是获披露的产品用途，不等同临床疗效的独立验证。[S2，p9](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)

| 期间与项目 | 收入及构成 | 解释 |
| --- | --- | --- |
| 2026H1 血液灌流器 | 8.6849 亿元；占同期总收入约 84.12%；同比 -10.02% | 仍是单一主导产品类别 |
| 2026H1 KHA 系列 | 约 1.57 亿元，同比 +96.59%；占总收入 15.23% | 属于灌流器内部系列，不能与上一行相加 |
| 2025 血液灌流器 | 16.6282 亿元，占总收入 82.65% | 用于补充完整年度结构 |
| 2025 胆红素吸附器 | 1.2428 亿元，占 6.18% | 第二项主要耗材产品 |
| 2025 管路／设备 | 分别占 3.91%／1.77% | 其余为分离器、透析粉液等 |

H1 核心产品占比按 868,485,755.06 ÷ 1,032,473,665.31 计算；与 KHA 披露中的四舍五入金额并非同一精度。
H1 灌流器毛利率 81.99%，同比下降 2.56 个百分点，不能用高毛利水平直接证明涨价。[S2，p12、p18](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)
完整年度收入结构来自 2025 年报，不能当成 2026Q3 分产品收入结构。[S3，p22](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)

### 2. 涨价性质核验

**未查到直接涨价证据。** 已检索巨潮 2026-01-01 至目标日的公告及投关标题，并核查三份定报、5 月和 9 月投关正文；该表述仅限本轮可核验资料范围。
最新取得的投关原件为 2026-09-15；未找到目标日前更新的投关记录或公司产品提价公告。

| 性质 | 可核验事实 | 判断边界 |
| --- | --- | --- |
| 公司产品直接价格调整 | 2025 年报明确：自 2025 年 9 月起，KHA130 **终端价**由 696 元/支主动降至 339 元/支 | 是历史直接降价，约 -51.29%；不是出厂提价，也未披露全部渠道净售价 |
| 设备价格 | 年报披露 DX-10 终端价格调降至 14.8 万元/台 | 也是降价；原文未在该段给出统一原价，不能虚算降幅 |
| 医院医疗服务收费 | H1 披露血液透析灌流费、血浆吸附费独立设项及各地落地 | 对应医疗服务项目和支付可及性，不能等同公司耗材出厂价上调 |
| 上游材料成本 | HA 树脂由公司提供核心配方、指导供应商定制生产，采购价综合原料、工序和合理利润确定 | 未查到本轮原料直接涨价幅度、全面短缺或成本传导的直接证据 |
| 产品结构及新品扩展 | KHA、PHA 等系列扩大适用患者与产品覆盖；H1 KHA 销量增速明显高于收入增速 | 能证明系列扩展、放量，不能证明相同 SKU 提价或高价产品占比提升 |
| 供给紧张 | 公司称库存处正常经营水平；金鼎二期在建设 | 未查到订单积压、缺货或供不应求的直接证据 |

价格调整及设备事实来自 [S3，p18-19](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)；医疗服务项目、原料和系列放量来自 [S2，p9-12](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)；库存、扩建来自 [S4，p2-3](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)。
2026-09-15 公司仍将 2025 年及 2026H1 业绩承压解释为竞争加剧、需求阶段性波动及主动降价等因素。
不能把上述历史降价机械外推成 2026-11-19 的最新成交价格，也不能把三季度利润改善归因于涨价。[S4，p4](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)

### 3. 需求、供给、库存、产能、竞争和客户

#### 需求与经营改善

2026H1 营收 10.32 亿元，同比 -8.99%；公司解释包括需求波动与竞争。
同期 KHA 系列销量 64.7 万支，同比 +299.7%，覆盖超过 1,000 家医院；收入仅增 96.59%，应同时观察量与价，不能只报放量。
海外收入 4,155.29 万元，同比 +20.37%，累计销往 101 个国家、在海外 2,000 多家医院应用，属于公司披露的市场覆盖与收入数据。[S2，p12](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)

2026Q3 单季营收 5.7808 亿元，同比 +37.11%；归母净利润 1.9268 亿元，同比 +203.40%；扣非净利润 1.8624 亿元，同比 +185.90%。
前三季度收入 16.1055 亿元，同比 +3.50%；归母净利润 5.7465 亿元，同比 +26.79%；经营现金流净额 7.3917 亿元，同比 +28.95%。
单季修复已经体现在财报，但 Q3 未分解具体 SKU 的量价及分产品收入，不能确认所有业务线同步恢复。[S1，p2](https://static.cninfo.com.cn/finalpage/2026-10-28/1225629804.PDF)

#### 供给、库存与产能

产品自主生产，以库存、下月销售计划、产能和经济产量排产；公司通常维持约两个月安全库存。
主材 HA 树脂由公司掌握配方和工艺、供应商按约生产，这支持其技术与供应组织方式，不能据此判断当日全产业链没有风险。[S2，p10](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)

| 指标 | 已披露数值 | 正确口径 |
| --- | --- | --- |
| 2025 行业分类产量 | 399.54 万支，同比 -39.70% | 年报医疗器械制造业实物口径，不是全部单项 SKU 产能 |
| 2025 行业分类销量 | 454.87 万支，同比 -23.70% | 不能直接当作终端实际治疗次数 |
| 2025 年末行业分类库存量 | 112.68 万支，同比 -34.29% | 是历史实物库存，不是 2026 年 9 月实时库存 |
| 2026-09-30 存货账面价值 | 2.4843 亿元，年初 2.9175 亿元 | 较年初下降 14.85%，不是同比下降 14.85%，也不是库存数量下降 |
| 2026 前三季度资产减值损失 | 2,687.55 万元 | 公司解释主要为存货跌价准备增加，存货减少不代表完全没有减值压力 |

产销及实物库存见 [S3，p23](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)；最新存货和减值见 [S1，p4、p7](https://static.cninfo.com.cn/finalpage/2026-10-28/1225629804.PDF)。
2025 年末公司对部分产能利用率较低的生产设备做减值测试，不能把这个局部事实扩大为所有生产线的利用率结论。[S3，p157](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)
2026-09-15 公司称金鼎产业园二期仍在建设，主要面向未来国内和海外需求；未披露该次问答对应的具体新增支数或当期利用率。
同次投关称库存量在正常经营水平，但未给出可独立复核的当期库存支数、终端治疗次数与完整产能利用率。[S4，p2-3](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)

#### 竞争与客户集中度

2026-05-13 公司披露持血液灌流器注册证的企业共十余家，其他企业业务规模相对较小。
这是公司对行业格局的表述，未给出独立、最新的市占率分母；不能据此虚构精确市占率。[S5，p2](https://static.cninfo.com.cn/finalpage/2026-05-13/1225304191.PDF)
2026-09-15 公司仍提示未来可能纳入国家或省级集采，届时毛利、净利影响取决于具体规则；“截至该次投关未纳入”不能承诺未来不会集采。[S4，p3](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)
2025 前五大客户销售占比 11.72%，最大客户 2.87%；经销收入占 99.39%。
单个直接客户集中度较低，但直客多为经销渠道，不能推断终端医院、地区或医保支付方同样分散；最新季度客户集中度未披露。[S3，p22、p24](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)

### 4. 研究结论与主要不确定性

该股基本面值得跟踪的依据是三季度收入及扣非利润修复、KHA 系列推广和海外业务增长。
现有证据更接近“降价、系列扩展与渠道推广背景下的经营修复”，不能归入已证实的直接涨价逻辑；技术入选与这一基本面判断须分别表述。[S1](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)[S3](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)

主要不确定性为：单季改善的持续性、竞争与潜在集采对净售价及利润的影响、渠道库存与终端治疗量披露不足、扩建产能的消化速度。
存货跌价准备增加与部分设备历史利用率偏低也需继续跟踪；现有公开证据不足以认定供不应求。
后续重点是同 SKU 的实际净售价和销量、新旧系列替代关系、终端治疗频次、库存账龄、产线利用率及新增产能进度，不以市场价格传闻填补缺项。

### 5. 一手来源与证据保存

- [S1：2026 年三季度报告，2026-10-28](https://static.cninfo.com.cn/finalpage/2026-10-28/1225629804.PDF)：经营修复、存货、减值。
- [S2：2026 年半年度报告，2026-08-07](https://static.cninfo.com.cn/finalpage/2026-08-07/1225461981.PDF)：产品、KHA 量销、渠道、采购、医保项目。
- [S3：2025 年年度报告，2026-04-28](https://static.cninfo.com.cn/finalpage/2026-04-28/1225211564.PDF)：收入结构、明确终端降价、实物产销、客户和设备减值。
- [S4：2026-09-15 投资者关系活动记录表](https://static.cninfo.com.cn/finalpage/2026-09-15/1225566502.PDF)：建设期产能、正常库存表述、竞争、集采及主动降价。
- [S5：2026-05-13 投资者关系活动记录表](https://static.cninfo.com.cn/finalpage/2026-05-13/1225304191.PDF)：注册企业数量和临床推广约束。

原件、21 条页级连续摘录、3 项可复算算式和 17 张关键完整页 PNG 保存于本日 `research_300529` 证据目录。
报告文字以原件为准；未披露事项保持缺项，不以较早期间或行业数据冒充目标日经营数据。

## 验证范围

20项相关测试通过；本日脚本编译、行数、UTF-8无BOM、JSON、本地链接及选股CSV/JSON一致性均检查。市场数据核验覆盖当日和近期策略窗口，不声称全历史回测数据已清洁。未新增跨窗口或OOS收益验证。

[错误原因与恢复记录](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/execution_notes.md>)

保留用户已有改动，未提交、推送、发布或修改AGENTS、策略、原sync配置。

## 飞书追加通知

2条消息均经HTTP成功状态及飞书业务码0确认，按清单、理由顺序发送，股票集合与顺序完全一致。
[完整消息正文](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/feishu_messages.json>)
[脱敏发送回执](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/feishu_receipts.json>)
[通知独立核验](<C:/Users/Remy/sensedeal/code/projects/personal/【investment/mytrading/artifacts/automation/sync/20261119/notification_verification.json>)
