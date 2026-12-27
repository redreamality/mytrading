# 模型发布后，模型厂和供应链股票怎样变化？

观察截止 2026-12-11，行情统一冻结至 2026-12-10 收盘。六家共 89 条发布记录，32 条有官方帖或文章的分钟字段，99 个可对齐的「发布 × 股票」首日观测。仅统计列出的通用、推理、编程模型与主要版本；不是所有版本、模态、地区上线或套餐的穷举。

**结论：发布本身不能稳定预测关联股票跑赢。** 港股发行人的波动很大，但日期对齐足以改变方向；云商、芯片商也不能合并成一个受益组合。

## 同市场基准对照

除胜率外，数值均为百分点。首日从前收盘算到事件交易日收盘；3 日、5 日同一起点。末列把仅知日期且恰逢交易日的事件全部按盘后处理，其余不变。

| 发布方 | 股票 | 首日样本 | 首日超额中位 | 跑赢比例 | 3日中位 | 5日中位（样本） | 对照日中位¹ | 盘后假设首日中位 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Anthropic | usAMZN.OQ | 20 | -0.01 | 45% | +0.08 | +0.56（20） | +0.12 | -0.06 |
| DeepSeek | usAMZN.OQ | 6 | +1.22 | 67% | +1.16 | +0.24（6） | -0.30 | +1.70 |
| DeepSeek | usNVDA.OQ | 15 | +0.85 | 67% | +0.77 | +2.05（15） | +0.05 | +0.07 |
| GLM | hk02513 | 6 | -0.26 | 50% | +9.85 | +15.25（6） | -2.40 | +10.56 |
| GLM | usAMZN.OQ | 6 | +0.03 | 50% | +0.52 | -0.44（6） | -0.08 | -2.05 |
| Gemini | usAVGO.OQ | 4 | +1.13 | 75% | +0.12 | +3.39（4） | -0.04 | +1.13 |
| Gemini | usGOOGL.OQ | 10 | +0.48 | 60% | +0.72 | +0.00（10） | -0.31 | +0.48 |
| MiniMax | hk00100 | 5 | +11.48 | 60% | +0.12 | +1.15（4） | -2.32 | -4.69 |
| MiniMax | usAMZN.OQ | 5 | -0.16 | 40% | +0.49 | -0.04（5） | -0.34 | -0.21 |
| OpenAI | usMSFT.OQ | 22 | -0.14 | 45% | -0.56 | +0.44（22） | -0.13 | -0.23 |

¹ 每次发布向前取最多 90 个交易日，匹配同星期几，剔除本厂已登记事件的前一日至后五日。先取每次对照中位再跨事件取中位。它不能控制财报、宏观数据或其他厂商同时发布。

DeepSeek-R1 在 2025-01-20 12:29 UTC 发帖。美股首个可交易日 1 月 21 日，NVDA 涨 2.27%，QQQ 涨 0.59%，超额 +1.68；到第 5 个交易日，累计超额变为 −12.56。1 月 27 日 NVDA 从 142.62 跌至 118.42（−16.97%）是后续交易日，不能作为公告首日反应。

## 样本与证据

- 模型厂：Gemini 用 Alphabet A 股 GOOGL；MiniMax（00100.HK）与智谱（02513.HK）从各自上市后计入。[Anthropic 的定价公告](https://www.anthropic.com/news/anthropic-prices-initial-public-offering)给出的 ANT 起始交易日为 2026-11-19；本样本内没有其上市后的合格事件。OpenAI、DeepSeek 未取得可匹配的发行人普通股日线。
- 云服务：[OpenAI 与微软的 Azure 合作](https://openai.com/index/microsoft-invests-in-and-partners-with-openai/)、[Anthropic 与 AWS 合作](https://www.anthropic.com/news/anthropic-amazon)。[AWS 于 2026-02-10 公告](https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-bedrock-adds-support-six-open-weights-models/)支持 DeepSeek V3.2、MiniMax M2.1、GLM 4.7 等；自该日将 AMZN 作为三家的已披露分销渠道。关系精确到厂商，不代表每个新版本当日已上架或贡献了可测收入。
- 芯片：[DeepSeek-V2 技术报告](https://arxiv.org/abs/2405.04434)披露训练硬件，NVDA 只表示设备敞口，不推断直接采购合同；关系从报告公开后计入。[博通 2026-04-06 8-K](https://www.sec.gov/Archives/edgar/data/1730168/000119312526144028/d87999d8k.htm)披露与 Google 的 TPU 合作，次日起计入 AVGO。未纳入只有概念标签的股票。
- 行情来源：[腾讯行情（日线请求示例）](https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=usNVDA.OQ,day,2025-01-15,2025-01-30,640,)。取未复权收盘价，剔除零成交记录；结果是价格收益而非含息总回报。美股减 QQQ、港股减盈富基金 02800.HK。基准含部分研究股票，未估计个股 beta。
- 时间字段是可追溯的公开披露，不等于直播第一次口播、权重开放或用户第一次可调用。[OpenAI RSS](https://openai.com/news/rss.xml) 采用其标注的 GMT，旧条目的 CMS 时间可能不同于真实公布时间；午夜占位值只作日期，优先采用能核实的官方具名公告帖。
- 有分钟的按交易所时区对齐，收盘时间及之后取下一交易日。只有日期时先将来源日期视为市场本地日期；中美跨区若在亚洲凌晨发布还可能落在美国前一交易日，双情景不能覆盖所有时差。日线含盘中发布前的走势，不能把前收盘当作读到公告后可以买到的价格。

## 跨年复核

下面是同口径的按年首日超额中位（百分点），括号为样本数。2026 是时间分层检查；样本是回顾选取，没有事前冻结的样本外交易检验。同日及相邻事件可能重叠，同一股票反复出现；没有逐条剔除财报、宏观冲击或进行多重检验校正，不从这些样本推断因果或显著性。

| 厂商 / 股票 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---:|---:|---:|---:|---:|
| Anthropic / usAMZN.OQ | — | -0.95 (1) | +1.28 (2) | +0.30 (6) | -0.05 (11) |
| DeepSeek / usAMZN.OQ | — | — | — | — | +1.22 (6) |
| DeepSeek / usNVDA.OQ | — | — | +0.35 (2) | +1.59 (7) | -0.22 (6) |
| GLM / hk02513 | — | — | — | — | -0.26 (6) |
| GLM / usAMZN.OQ | — | — | — | — | +0.03 (6) |
| Gemini / usAVGO.OQ | — | — | — | — | +1.13 (4) |
| Gemini / usGOOGL.OQ | — | -0.16 (1) | +0.63 (2) | +1.05 (2) | +0.22 (5) |
| MiniMax / hk00100 | — | — | — | — | +11.48 (5) |
| MiniMax / usAMZN.OQ | — | — | — | — | -0.16 (5) |
| OpenAI / usMSFT.OQ | +1.60 (1) | +0.41 (1) | -0.05 (3) | -0.24 (8) | -1.40 (9) |

## 公告台账

UTC 为世界时，北京时间加八小时。日期列保留来源日历日。空缺分钟不进行插补。

| 来源日期 | 厂商 | 版本 / 公告 | UTC 分钟 | 证据 |
|---|---|---|---|---|
| 2022-11-30 | OpenAI | Introducing ChatGPT | 2022-11-30T08:00Z | [官方 RSS；非直播实测](https://openai.com/index/chatgpt) |
| 2023-03-14 | Anthropic | introducing-claude | — | [官网文章日期](https://www.anthropic.com/news/introducing-claude) |
| 2023-03-14 | OpenAI | GPT-4 | — | [官方 RSS；非直播实测](https://openai.com/index/gpt-4) |
| 2023-07-11 | Anthropic | claude-2 | — | [官网文章日期](https://www.anthropic.com/news/claude-2) |
| 2023-11-21 | Anthropic | claude-2-1 | — | [官网文章日期](https://www.anthropic.com/news/claude-2-1) |
| 2023-12-06 | Gemini | Introducing Gemini: Google’s most capable AI model yet | 2023-12-06T15:00Z | [官网文章 datePublished](https://blog.google/technology/ai/google-gemini-ai/) |
| 2024-02-15 | Gemini | Introducing Gemini 1.5, Google's next-generation AI model | 2024-02-15T15:00Z | [官网文章 datePublished](https://blog.google/technology/ai/google-gemini-next-generation-model-february-2024/) |
| 2024-03-04 | Anthropic | claude-3-family | — | [官网文章日期](https://www.anthropic.com/news/claude-3-family) |
| 2024-05-06 | DeepSeek | V2 | — | [官方仓库发布记录](https://github.com/deepseek-ai/DeepSeek-V2) |
| 2024-05-13 | OpenAI | Hello GPT-4o | 2024-05-13T10:05Z | [官方 RSS；非直播实测](https://openai.com/index/hello-gpt-4o) |
| 2024-06-05 | GLM | GLM-4-9B 开放权重 | — | [官方仓库发布记录](https://github.com/THUDM/GLM-4) |
| 2024-06-20 | Anthropic | claude-3-5-sonnet | 2024-06-20T14:03Z | [官方账号具名公告帖](https://x.com/AnthropicAI/status/1803790676988920098) |
| 2024-09-05 | DeepSeek | V2.5 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2024-09-12 | OpenAI | Introducing OpenAI o1 | 2024-09-12T10:03Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-openai-o1-preview) |
| 2024-12-05 | OpenAI | o1 正式版 / ChatGPT Pro | 2024-12-05T10:30Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-chatgpt-pro/) |
| 2024-12-11 | Gemini | Google introduces Gemini 2.0: A new AI model for the agentic era | 2024-12-11T15:30Z | [官网文章 datePublished](https://blog.google/technology/google-deepmind/google-gemini-ai-update-december-2024/) |
| 2024-12-26 | DeepSeek | V3 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-01-15 | MiniMax | Text-01/VL-01 | — | [官方版本日期](https://platform.minimax.io/docs/release-notes/models) |
| 2025-01-20 | DeepSeek | R1 | 2025-01-20T12:29Z | [官方账号公告帖](https://x.com/deepseek_ai/status/1881318130334814301) |
| 2025-01-31 | OpenAI | OpenAI o3-mini | 2025-01-31T11:00Z | [官方 RSS；非直播实测](https://openai.com/index/openai-o3-mini) |
| 2025-02-24 | Anthropic | claude-3-7-sonnet | — | [官网文章日期](https://www.anthropic.com/news/claude-3-7-sonnet) |
| 2025-02-27 | OpenAI | GPT-4.5 | — | [官网研究预览](https://openai.com/index/introducing-gpt-4-5/) |
| 2025-03-24 | DeepSeek | V3-0324 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-03-25 | Gemini | Gemini 2.5: Our newest Gemini model with thinking | 2025-03-25T17:00Z | [官网文章 datePublished](https://blog.google/technology/google-deepmind/gemini-model-thinking-updates-march-2025/) |
| 2025-04-14 | OpenAI | Introducing GPT-4.1 in the API | 2025-04-14T10:00Z | [官方 RSS；非直播实测](https://openai.com/index/gpt-4-1) |
| 2025-04-16 | OpenAI | Introducing OpenAI o3 and o4-mini | 2025-04-16T10:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-o3-and-o4-mini) |
| 2025-05-22 | Anthropic | claude-4 | — | [官网文章日期](https://www.anthropic.com/news/claude-4) |
| 2025-05-28 | DeepSeek | R1-0528 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-06-16 | MiniMax | M1 | — | [官方版本日期](https://github.com/MiniMax-AI/MiniMax-M1) |
| 2025-07-28 | GLM | GLM-4.5 | — | [官方版本日期](https://z.ai/blog/glm-4.5) |
| 2025-08-05 | Anthropic | claude-opus-4-1 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-4-1) |
| 2025-08-05 | OpenAI | gpt-oss | — | [官网文章日期](https://openai.com/index/introducing-gpt-oss/) |
| 2025-08-07 | OpenAI | Introducing GPT-5 | 2025-08-07T17:11Z | [官方账号具名公告帖](https://x.com/OpenAI/status/1953504357821165774) |
| 2025-08-21 | DeepSeek | V3.1 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-09-22 | DeepSeek | V3.1-Terminus | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-09-29 | Anthropic | claude-sonnet-4-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-sonnet-4-5) |
| 2025-09-29 | DeepSeek | V3.2-Exp | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-09-30 | GLM | GLM-4.6 | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2025-10-15 | Anthropic | claude-haiku-4-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-haiku-4-5) |
| 2025-10-27 | MiniMax | M2 | — | [官方版本日期](https://platform.minimax.io/docs/release-notes/models) |
| 2025-11-12 | OpenAI | GPT-5.1: A smarter, more conversational ChatGPT | — | [官方 RSS；非直播实测](https://openai.com/index/gpt-5-1) |
| 2025-11-18 | Gemini | Gemini 3: Introducing the latest Gemini AI model from Google | 2025-11-18T16:00Z | [官网文章 datePublished](https://blog.google/products/gemini/gemini-3/) |
| 2025-11-24 | Anthropic | claude-opus-4-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-4-5) |
| 2025-12-01 | DeepSeek | V3.2 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2025-12-11 | OpenAI | Introducing GPT-5.2 | — | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-5-2) |
| 2025-12-22 | GLM | GLM-4.7 | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2025-12-22 | MiniMax | M2.1 | — | [官方版本日期](https://platform.minimax.io/docs/release-notes/models) |
| 2026-02-05 | Anthropic | claude-opus-4-6 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-4-6) |
| 2026-02-05 | OpenAI | Introducing GPT-5.3-Codex | — | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-5-3-codex) |
| 2026-02-11 | GLM | GLM-5 | 2026-02-11T17:33Z | [官方账号具名公告帖](https://x.com/Zai_org/status/2021638634739527773) |
| 2026-02-12 | MiniMax | M2.5 | — | [官方版本日期](https://www.minimax.io/blog/minimax-m25) |
| 2026-02-17 | Anthropic | claude-sonnet-4-6 | — | [官网文章日期](https://www.anthropic.com/news/claude-sonnet-4-6) |
| 2026-02-19 | Gemini | Gemini 3.1 Pro: Announcing our latest Gemini AI model | 2026-02-19T16:00Z | [官网文章 datePublished](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-pro/) |
| 2026-03-05 | OpenAI | Introducing GPT-5.4 | 2026-03-05T10:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-5-4) |
| 2026-03-18 | MiniMax | M2.7 | — | [官方版本日期](https://platform.minimax.io/docs/release-notes/models) |
| 2026-04-07 | GLM | GLM-5.1 | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2026-04-16 | Anthropic | claude-opus-4-7 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-4-7) |
| 2026-04-23 | OpenAI | Introducing GPT-5.5 | 2026-04-23T11:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-5-5) |
| 2026-04-24 | DeepSeek | V4 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-05-28 | Anthropic | claude-opus-4-8 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-4-8) |
| 2026-06-01 | MiniMax | M3 | 2026-05-31T17:31Z | [官网文章 datePublished](https://www.minimax.io/blog/minimax-m3) |
| 2026-06-09 | Anthropic | claude-fable-5-mythos-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-fable-5-mythos-5) |
| 2026-06-16 | GLM | GLM-5.2 | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2026-06-30 | Anthropic | claude-sonnet-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-sonnet-5) |
| 2026-07-09 | OpenAI | GPT-5.6: Frontier intelligence that scales with your ambition | 2026-07-09T10:00Z | [官方 RSS；非直播实测](https://openai.com/index/gpt-5-6) |
| 2026-07-24 | Anthropic | claude-opus-5 | — | [官网文章日期](https://www.anthropic.com/news/claude-opus-5) |
| 2026-07-31 | DeepSeek | V4-Flash | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-08-13 | DeepSeek | V4-Pro-GA | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-08-18 | GLM | GLM-5.3 | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2026-08-21 | DeepSeek | V4-Flash-Vision-Exp | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-08-26 | GLM | GLM-5.3-Flash | — | [官方版本日期](https://docs.z.ai/release-notes/new-released) |
| 2026-09-03 | OpenAI | GPT-6 Astra: A new generation of intelligence | 2026-09-03T11:00Z | [官方 RSS；非直播实测](https://openai.com/index/gpt-6-astra) |
| 2026-09-10 | DeepSeek | V4.1-Flash | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-09-22 | Anthropic | claude-opus-5-5 | — | [官网文章日期](https://www.anthropic.com/claude-opus-5-5) |
| 2026-09-22 | OpenAI | Introducing GPT-6 Sol and Luna | 2026-09-22T18:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-6-sol-and-luna) |
| 2026-09-28 | Anthropic | claude-sonnet-5-5 | — | [官网文章日期](https://www.anthropic.com/claude-sonnet-5-5) |
| 2026-09-29 | OpenAI | Introducing GPT-6.1 Sol | 2026-09-29T17:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-6-1-sol) |
| 2026-09-30 | Gemini | Introducing Gemini 4 Argon | 2026-09-30T20:00Z | [官网文章 datePublished](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-argon/) |
| 2026-10-07 | Anthropic | claude-haiku-5-5 | — | [官网文章日期](https://www.anthropic.com/claude-haiku-5-5) |
| 2026-10-17 | DeepSeek | V4.1-Flash-1017 | — | [官方 API 更新日期](https://api-docs.deepseek.com/updates) |
| 2026-10-19 | MiniMax | M3.1-Flash | — | [官方版本日期](https://www.minimax.io/blog/minimax-m31f) |
| 2026-10-26 | OpenAI | Introducing GPT-6.1 Terra | 2026-10-26T18:00Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-6-1-terra) |
| 2026-10-28 | Gemini | Introducing Gemini 4 Carbon | 2026-10-28T17:00Z | [官网文章 datePublished](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-carbon/) |
| 2026-11-09 | Anthropic | claude-fable-and-mythos-5-2 | — | [官网文章日期](https://www.anthropic.com/claude-fable-and-mythos-5-2) |
| 2026-11-12 | Gemini | Introducing Gemini 4 Hydrogen for Agentic Workflows | 2026-11-12T18:00Z | [官网文章 datePublished](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/) |
| 2026-11-17 | OpenAI | Introducing GPT-6.2 Astra and Sol | 2026-11-17T17:45Z | [官方 RSS；非直播实测](https://openai.com/index/introducing-gpt-6-2-astra-sol) |
| 2026-11-18 | Gemini | Introducing Gemini 4 Neon | 2026-11-18T21:00Z | [官网文章 datePublished](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/) |
| 2026-11-23 | GLM | GLM-5.4 | 2026-11-23T10:01Z | [官方账号具名公告帖](https://x.com/Zai_org/status/2124805514722771349) |
| 2026-12-04 | MiniMax | M4 | 2026-12-04T12:00Z | [官网文章 datePublished](https://www.minimax.io/blog/m4) |

## 复算

[事件 JSON](../../research/model-releases/notices.json) · [含基准与顺延情景的收益 CSV](../../research/model-releases/daily-reactions.csv)。原始日线位于 data/model-release-daily/。从仓库根目录运行：

```powershell
./scripts/research/collect_model_notices.ps1
./scripts/research/fetch_model_event_prices.ps1
uv run python scripts/research/model_notice_returns.py
uv run python scripts/research/render_model_notice_study.py
```
