GITHUB = "https://github.com/QwenLM/"
HF = "https://huggingface.co/Qwen/"
BLOG = "https://qwenlm.github.io/blog/"
GROUP = "https://home.alibabagroup.com/en-US/document-"
STUDIO = "https://docs.modelstudio.console.alibabacloud.com/en/model-studio/newly-released-models"
EARLY = GITHUB + "Qwen"
THREE = GITHUB + "Qwen3"
NEXT = GITHUB + "Qwen3.5"
FOUR = GITHUB + "Qwen4"


def _weights(name, date, source, license="Apache 2.0", *, repo=None, utc=None):
    status = "开源许可" if license == "Apache 2.0" else "开放权重"
    note = f"{date} 发布该版权重，适用 {license}。"
    row = ("阿里巴巴", name, date, source, status, note, HF + (repo or name))
    if utc:
        return (*row[:5], note + "时间取官方博客发布字段。", row[6], utc)
    return row


def _service(name, date, source=STUDIO, *, utc=None):
    event = "阿里云服务上线" if source == STUDIO else "官方发布"
    note = f"{date} {event}，该版为专有服务，未发布权重许可。"
    row = ("阿里巴巴", name, date, source, "闭源服务", note, "")
    if utc:
        return (*row[:5], note + "时间取官方博客发布字段。", "", utc)
    return row


# 同日多个尺寸只选代表型号，避免把 72B 的特殊条款套到其他尺寸。
ROWS = [
    _service("Qwen 通义千问首发", "2023-04-11", GROUP + "1582482069362049024"),
    _weights("Qwen-7B", "2023-08-03", EARLY, "通义千问专用许可"),
    _weights("Qwen-14B", "2023-09-25", EARLY, "通义千问专用许可"),
    _service("Qwen 通义千问 2.0", "2023-10-31", GROUP + "1656794610027986944"),
    _weights("Qwen-72B", "2023-11-30", EARLY, "通义千问专用许可"),
    _weights("Qwen1.5-72B", "2024-02-05", THREE, "通义千问专用许可"),
    _weights("Qwen1.5-MoE-A2.7B", "2024-03-28", THREE, "通义千问专用许可"),
    _weights("CodeQwen1.5-7B", "2024-04-16", BLOG + "codeqwen1.5/", "通义千问研究许可"),
    _weights("Qwen1.5-110B", "2024-04-25", BLOG + "qwen1.5-110b/", "通义千问专用许可"),
    _weights("Qwen2-72B", "2024-06-06", THREE, "通义千问专用许可"),
    _weights("Qwen2.5-72B", "2024-09-19", THREE, "通义千问专用许可"),
    _weights("Qwen2.5-Coder-32B-Instruct", "2024-11-12", BLOG + "qwen2.5-coder-family/"),
    _weights("Qwen QwQ-32B-Preview", "2024-11-28", BLOG + "qwq-32b-preview/", repo="QwQ-32B-Preview"),
    _service("Qwen2.5-Max", "2025-01-28", BLOG + "qwen2.5-max/", utc="2025-01-28T15:00Z"),
    _weights("Qwen QwQ-32B", "2025-03-06", BLOG + "qwq-32b/", repo="QwQ-32B"),
    _weights("Qwen3-235B-A22B", "2025-04-29", BLOG + "qwen3/", utc="2025-04-28T20:00Z"),
    _weights("Qwen3-235B-A22B-Instruct-2507", "2025-07-21", THREE),
    _weights("Qwen3-Coder-480B-A35B-Instruct", "2025-07-22", BLOG + "qwen3-coder/",
             utc="2025-07-22T13:00Z"),
    _weights("Qwen3-235B-A22B-Thinking-2507", "2025-07-25", THREE),
    _service("Qwen3-Max-Preview", "2025-09-05"),
    _weights("Qwen3-Next-80B-A3B-Thinking", "2025-09-11", NEXT),
    _service("Qwen3-Max", "2025-09-24"),
    _service("Qwen3-Max-2026-01-23", "2026-01-23"),
    _weights("Qwen3-Coder-Next", "2026-02-03", HF + "Qwen3-Coder-Next/commits/main"),
    _weights("Qwen3.5-397B-A17B", "2026-02-16", NEXT),
    _weights("Qwen3.5-122B-A10B", "2026-02-24", NEXT),
    _weights("Qwen3.5-9B", "2026-03-02", NEXT),
    _service("Qwen3.6-Plus", "2026-04-01"),
    _service("Qwen3.6-Max-Preview", "2026-04-14"),
    _weights("Qwen3.6-35B-A3B", "2026-04-16", NEXT),
    _weights("Qwen3.6-27B", "2026-04-22", NEXT),
    _service("Qwen3.7-Max", "2026-05-20"),
    _service("Qwen3.7-Plus", "2026-06-01"),
    _service("Qwen3.7-Flash", "2026-07-21"),
    _service("Qwen3.8-Max", "2026-08-02"),
    _weights("Qwen3.8-2.4T-A95B", "2026-08-12", NEXT, "Qwen 专用许可"),
    _weights("Qwen3.8-27B", "2026-08-14", NEXT),
    _weights("Qwen3.8-Flash-Next", "2026-08-26", FOUR, "Qwen 专用许可"),
    _service("Qwen4-Max-Preview", "2026-11-11"),
    _service("Qwen4-Max", "2026-11-16"),
    _weights("Qwen4-35B-A3B", "2026-12-04", FOUR),
]
