KIMI = "https://www.kimi.com/blog/"
SEED = "https://seed.bytedance.com/zh/seed_model_portfolio"
GROK = "https://x.ai/news"

ROWS = [
    (
        "月之暗面", f"Kimi {name}", day, KIMI, "开放权重",
        f"{day} 官方研究博客列出该版，模型卡为 Modified MIT，含附加条款。",
        f"https://huggingface.co/moonshotai/Kimi-{slug}",
    )
    for name, slug, day in [
        ("K2", "K2-Instruct", "2025-07-11"),
        ("K2 Thinking", "K2-Thinking", "2025-11-06"),
        ("K2.5", "K2.5", "2026-01-27"),
        ("K2.6", "K2.6", "2026-04-20"),
    ]
] + [
    (
        "月之暗面", "Kimi K3", "2026-07-16", KIMI + "kimi-k3", "尚未开放",
        "2026-07-16 上线服务，公告称 7 月 27 日前另发权重。后续为 Kimi K3 专用许可。",
        "https://huggingface.co/moonshotai/Kimi-K3",
    ),
    (
        "月之暗面", "Kimi K3.1 Pro", "2026-10-24", KIMI + "kimi-k3-1-pro", "尚未开放",
        "2026-10-24 上线服务，公告称 11 月 4 日前另发权重。后续为 Kimi K3.1 Pro 专用许可。",
        "https://huggingface.co/moonshotai/Kimi-K3.1-Pro",
    ),
] + [
    (
        "字节跳动", f"豆包 {name}", day, SEED, "闭源服务",
        f"{day} 为字节 Seed 模型目录标注日期；按服务版本记录，未见该版权重分发许可。", "",
    )
    for name, day in [
        ("1.5 Pro", "2025-01-22"),
        ("Seed 1.6", "2025-06-25"),
        ("Seed 1.8", "2025-12-17"),
        ("Seed 2.0", "2026-02-14"),
        ("Seed 2.1", "2026-06-23"),
    ]
] + [
    (
        "Mistral", name, day, f"https://mistral.ai/news/{post}/", "开源许可",
        f"{day} 官方发布文章明确采用 Apache 2.0 许可开放模型权重。",
        f"https://huggingface.co/mistralai/{slug}",
    )
    for name, day, post, slug in [
        ("Mistral 7B", "2023-09-27", "announcing-mistral-7b", "Mistral-7B-v0.1"),
        ("Mistral Mixtral 8x7B", "2023-12-11", "mixtral-of-experts", "Mixtral-8x7B-v0.1"),
        ("Mistral Small 3.1", "2025-03-17", "mistral-small-3-1", "Mistral-Small-3.1-24B-Instruct-2503"),
        ("Mistral Large 3", "2025-12-02", "mistral-3", "Mistral-Large-3-675B-Instruct-2512"),
    ]
] + [
    (
        "xAI", "Grok-1 基座权重", "2024-03-17", GROK + "/grok-os", "开源许可",
        "2024-03-17 公开基座权重与网络架构，采用 Apache 2.0；此日不是聊天产品首发。",
        "https://github.com/xai-org/grok",
    ),
] + [
    (
        "xAI", f"Grok {version}", day, GROK, "闭源服务",
        f"{day} 为官方产品公告归档日期，按当次服务发布记录，未见同步开放的权重许可。", "",
    )
    for version, day in [
        ("2 Beta", "2024-08-13"),
        ("3 Beta", "2025-02-19"),
        ("4", "2025-07-09"),
        ("4.1", "2025-11-17"),
        ("4.7", "2026-09-21"),
    ]
]
