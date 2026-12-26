# 上交所四条指数定期调样原始资料

2021 年 12 月至 2026 年 12 月，依据[上交所指数公告](https://www.sse.com.cn/market/sseindex/diclosure/)的 21 期原文和附件，提取 [724 条调入记录](../../data/index_rebalance/sse.csv)。上证 50、180、380 分别有 53、186、418 条，科创 50 有 67 条。同股同日进入不同指数分别计数；不含备选名单及临时调整。

公告日期可点击查看原文。调整收盘日为公告所说的“收市后生效”，首日为[上证综指日线](../../data/index/sh000001.csv)中其后第一个交易日，即明细中的 effective。注意 2022 和 2024 年 9 月跨中秋休市。表中数字为调入只数，— 表示不在该期调整范围，0 表示明确未调整。

| 公告日 | 调整收盘日 | 新名单首日 | 上证50 | 上证180 | 上证380 | 科创50 |
|---|---|---|---:|---:|---:|---:|
| [2021-11-26](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20211126_5644497.shtml) | 2021-12-10 | 2021-12-13 | 5 | 18 | 38 | 5 |
| [2022-02-25](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20220225_5695296.shtml) | 2022-03-11 | 2022-03-14 | — | — | — | 5 |
| [2022-05-27](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20220527_5702708.shtml) | 2022-06-10 | 2022-06-13 | 5 | 18 | 38 | 5 |
| [2022-08-26](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20220826_5707512.shtml) | 2022-09-09 | 2022-09-13 | — | — | — | 5 |
| [2022-11-25](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20221125_5712726.shtml) | 2022-12-09 | 2022-12-12 | 5 | 18 | 38 | 5 |
| [2023-02-24](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20230224_5716888.shtml) | 2023-03-10 | 2023-03-13 | — | — | — | 5 |
| [2023-05-26](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20230526_5721790.shtml) | 2023-06-09 | 2023-06-12 | 5 | 18 | 38 | 2 |
| [2023-08-25](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20230825_5725641.shtml) | 2023-09-08 | 2023-09-11 | — | — | — | 2 |
| [2023-11-24](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20231124_5730732.shtml) | 2023-12-08 | 2023-12-11 | 5 | 18 | 38 | 1 |
| [2024-02-23](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20240223_5735673.shtml) | 2024-03-08 | 2024-03-11 | — | — | — | 3 |
| [2024-05-31](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20240531_10758201.shtml) | 2024-06-14 | 2024-06-17 | 5 | 18 | 38 | 3 |
| [2024-08-30](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20240830_10761173.shtml) | 2024-09-13 | 2024-09-18 | — | — | — | 2 |
| [2024-11-29](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20241129_10765176.shtml) | 2024-12-13 | 2024-12-16 | 5 | 18 | 38 | 0 |
| [2025-02-28](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20250228_10773107.shtml) | 2025-03-14 | 2025-03-17 | — | — | — | 3 |
| [2025-05-30](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20250530_10780448.shtml) | 2025-06-13 | 2025-06-16 | 4 | 18 | 38 | 1 |
| [2025-08-29](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20250829_10790116.shtml) | 2025-09-12 | 2025-09-15 | — | — | — | 1 |
| [2025-11-28](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20251128_10800153.shtml) | 2025-12-12 | 2025-12-15 | 4 | 7 | 38 | 2 |
| [2026-02-27](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20260227_10810439.shtml) | 2026-03-13 | 2026-03-16 | — | — | — | 3 |
| [2026-05-29](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20260529_10820183.shtml) | 2026-06-12 | 2026-06-15 | 5 | 17 | 38 | 4 |
| [2026-08-28](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20260828_10830242.shtml) | 2026-09-11 | 2026-09-14 | — | — | — | 5 |
| [2026-11-27](https://www.sse.com.cn/market/sseindex/diclosure/c/c_20261127_10839235.shtml) | 2026-12-11 | 2026-12-14 | 5 | 18 | 38 | 5 |

最早六期直接读取网页表格；2025 年 9 月使用 WPS 附件，其他 14 期按 PDF 调入列坐标读取。2022 年 3 月公告未写明只数，按表格计数；其余各期对照公告核验总数。2024 年 12 月科创 50 无变动，明细没有对应行。名单只反映当期选样结果，不能用来证明排名临界股必然入选或推断被动资金的成交量。
