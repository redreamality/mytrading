import json

import pandas as pd

from model_notice_returns import ROOT, WORK


events = pd.DataFrame(json.loads((WORK/"notices.json").read_text(encoding="utf-8")))
obs = pd.read_csv(WORK/"daily-reactions.csv")
key = ["maker", "model", "symbol"]
main = obs[obs.scenario.eq("main")].set_index(key)
late = main.copy()
late.update(obs[obs.scenario.eq("after_close")].set_index(key)[["excess_1"]])
target = ROOT/"docs/research/model-release-stock-reactions.md"
lines = ["# 模型发布后，模型厂和供应链股票怎样变化？", "",
         "观察截止 2026-12-11，行情统一冻结至 2026-12-10 收盘。"
         f"六家共 {len(events)} 条发布记录，{events.utc.astype(bool).sum()} 条有官方帖或文章的分钟字段，"
         f"{len(main)} 个可对齐的「发布 × 股票」首日观测。仅统计列出的通用、推理、编程模型与主要版本；"
         "不是所有版本、模态、地区上线或套餐的穷举。", "",
         "**结论：发布本身不能稳定预测关联股票跑赢。** 港股发行人的波动很大，"
         "但日期对齐足以改变方向；云商、芯片商也不能合并成一个受益组合。", "",
         "## 同市场基准对照", "",
         "除胜率外，数值均为百分点。首日从前收盘算到事件交易日收盘；3 日、5 日同一起点。"
         "末列把仅知日期且恰逢交易日的事件全部按盘后处理，其余不变。", "",
         "| 发布方 | 股票 | 首日样本 | 首日超额中位 | 跑赢比例 | 3日中位 | 5日中位（样本） | 对照日中位¹ | 盘后假设首日中位 |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
for (maker,symbol), g in main.groupby(level=["maker","symbol"]):
    val = late.xs((maker,symbol),level=("maker","symbol")).excess_1.median()
    lines.append(f"| {maker} | {symbol} | {len(g)} | {g.excess_1.median():+.2f} | "
                 f"{g.excess_1.gt(0).mean():.0%} | {g.excess_3.median():+.2f} | "
                 f"{g.excess_5.median():+.2f}（{g.excess_5.count()}） | {g.control_median.median():+.2f} | {val:+.2f} |")
lines += ["", "¹ 每次发布向前取最多 90 个交易日，匹配同星期几，剔除本厂已登记事件的前一日至后五日。"
          "先取每次对照中位再跨事件取中位。它不能控制财报、宏观数据或其他厂商同时发布。", "",
          "DeepSeek-R1 在 2025-01-20 12:29 UTC 发帖。美股首个可交易日 1 月 21 日，"
          "NVDA 涨 2.27%，QQQ 涨 0.59%，超额 +1.68；到第 5 个交易日，累计超额变为 −12.56。"
          "1 月 27 日 NVDA 从 142.62 跌至 118.42（−16.97%）是后续交易日，不能作为公告首日反应。", "",
          "## 样本与证据", "",
          "- 模型厂：Gemini 用 Alphabet A 股 GOOGL；MiniMax（00100.HK）与智谱（02513.HK）从各自上市后计入。"
          "[Anthropic 的定价公告](https://www.anthropic.com/news/anthropic-prices-initial-public-offering)给出的 ANT 起始交易日为 2026-11-19；本样本内没有其上市后的合格事件。OpenAI、DeepSeek 未取得可匹配的发行人普通股日线。",
          "- 云服务：[OpenAI 与微软的 Azure 合作](https://openai.com/index/microsoft-invests-in-and-partners-with-openai/)、"
          "[Anthropic 与 AWS 合作](https://www.anthropic.com/news/anthropic-amazon)。"
          "[AWS 于 2026-02-10 公告](https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-bedrock-adds-support-six-open-weights-models/)支持 DeepSeek V3.2、MiniMax M2.1、GLM 4.7 等；自该日将 AMZN 作为三家的已披露分销渠道。关系精确到厂商，不代表每个新版本当日已上架或贡献了可测收入。",
          "- 芯片：[DeepSeek-V2 技术报告](https://arxiv.org/abs/2405.04434)披露训练硬件，NVDA 只表示设备敞口，不推断直接采购合同；关系从报告公开后计入。"
          "[博通 2026-04-06 8-K](https://www.sec.gov/Archives/edgar/data/1730168/000119312526144028/d87999d8k.htm)披露与 Google 的 TPU 合作，次日起计入 AVGO。未纳入只有概念标签的股票。",
          "- 行情来源：[腾讯行情（日线请求示例）](https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=usNVDA.OQ,day,2025-01-15,2025-01-30,640,)。"
          "取未复权收盘价，剔除零成交记录；结果是价格收益而非含息总回报。美股减 QQQ、港股减盈富基金 02800.HK。基准含部分研究股票，未估计个股 beta。",
          "- 时间字段是可追溯的公开披露，不等于直播第一次口播、权重开放或用户第一次可调用。"
          "[OpenAI RSS](https://openai.com/news/rss.xml) 采用其标注的 GMT，旧条目的 CMS 时间可能不同于真实公布时间；午夜占位值只作日期，优先采用能核实的官方具名公告帖。",
          "- 有分钟的按交易所时区对齐，收盘时间及之后取下一交易日。只有日期时先将来源日期视为市场本地日期；中美跨区若在亚洲凌晨发布还可能落在美国前一交易日，双情景不能覆盖所有时差。"
          "日线含盘中发布前的走势，不能把前收盘当作读到公告后可以买到的价格。", "",
          "## 跨年复核", "",
          "下面是同口径的按年首日超额中位（百分点），括号为样本数。2026 是时间分层检查；样本是回顾选取，没有事前冻结的样本外交易检验。"
          "同日及相邻事件可能重叠，同一股票反复出现；没有逐条剔除财报、宏观冲击或进行多重检验校正，不从这些样本推断因果或显著性。", "",
          "| 厂商 / 股票 | 2022 | 2023 | 2024 | 2025 | 2026 |", "|---|---:|---:|---:|---:|---:|"]
for (maker,sym),g in main.groupby(level=["maker","symbol"]):
    by = g.groupby(g.date.str[:4]).excess_1
    cells = [f"{by.get_group(y).median():+.2f} ({len(by.get_group(y))})" if y in by.groups else "—" for y in map(str, range(2022,2027))]
    lines.append("| "+" | ".join([maker+" / "+sym,*cells])+" |")
lines += ["", "## 公告台账", "", "UTC 为世界时，北京时间加八小时。日期列保留来源日历日。空缺分钟不进行插补。", "",
          "| 来源日期 | 厂商 | 版本 / 公告 | UTC 分钟 | 证据 |", "|---|---|---|---|---|"]
for e in events.itertuples():
    lines.append(f"| {e.date} | {e.maker} | {e.model} | {e.utc or '—'} | [{e.evidence}]({e.source}) |")
lines += ["", "## 复算", "", "[事件 JSON](../../research/model-releases/notices.json) · "
          "[含基准与顺延情景的收益 CSV](../../research/model-releases/daily-reactions.csv)。原始日线位于 data/model-release-daily/。从仓库根目录运行：", "",
          "```powershell", "./scripts/research/collect_model_notices.ps1", "./scripts/research/fetch_model_event_prices.ps1",
          "uv run python scripts/research/model_notice_returns.py","uv run python scripts/research/render_model_notice_study.py","```"]
target.write_text("\n".join(lines)+"\n",encoding="utf-8")
