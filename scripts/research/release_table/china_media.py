GH = "https://github.com/"
HF = "https://huggingface.co/"
SEED = "https://seed.bytedance.com/zh/blog_list/visual"
VL = GH + "QwenLM/Qwen3-VL"
IMAGE = GH + "QwenLM/Qwen-Image"

ROWS = [
    ("阿里巴巴", "Qwen-VL-Chat", "2023-08-22", GH + "QwenLM/Qwen-VL", "开放权重",
     "千问仓库记录视觉语言模型权重开放，采用通义千问专用许可。", HF + "Qwen/Qwen-VL-Chat", "视觉理解"),
] + [
    ("阿里巴巴", name, day, post, "开源许可",
     "按千问官方仓库的发布日。所列权重采用 Apache 2.0，不外推至全部参数规模。", HF + "Qwen/" + name, kind)
    for name, day, post, kind in [
        ("Qwen2-VL-7B-Instruct", "2024-08-30", VL, "视觉理解"),
        ("Qwen2.5-VL-7B-Instruct", "2025-01-28", VL, "视觉理解"),
        ("Qwen3-VL-235B-A22B-Instruct", "2025-09-23", VL, "视觉理解"),
        ("Qwen-Image", "2025-08-04", IMAGE, "图像"),
        ("Qwen-Image-Edit", "2025-08-18", IMAGE, "图像"),
        ("Qwen-Image-2512", "2025-12-31", IMAGE, "图像"),
        ("Qwen3-TTS-12Hz-1.7B-Base", "2026-01-22", GH + "QwenLM/Qwen3-TTS", "音频"),
    ]
] + [
    ("阿里巴巴", "万相 " + name, day, GH + "Wan-Video/" + series, "开源许可",
     "万相官方仓库记录推理代码和权重公开日期；文生视频模型卡为 Apache 2.0。", HF + "Wan-AI/" + name, "视频")
    for name, day, series in [
        ("Wan2.1-T2V-14B", "2025-02-25", "Wan2.1"),
        ("Wan2.2-T2V-A14B", "2025-07-28", "Wan2.2"),
    ]
] + [
    ("腾讯", "混元 " + name, day, GH + "Tencent-Hunyuan/" + project, "开放权重",
     "按腾讯混元仓库的版本发布记录，权重采用混元社区许可。", HF + "tencent/" + name, kind)
    for name, day, project, kind in [
        ("HunyuanVideo", "2024-12-03", "HunyuanVideo", "视频"),
        ("HunyuanVideo-I2V", "2025-03-06", "HunyuanVideo", "视频"),
        ("HunyuanVideo-1.5", "2025-11-20", "HunyuanVideo-1.5", "视频"),
        ("HunyuanImage-3.0", "2025-09-28", "HunyuanImage-3.0", "图像"),
    ]
] + [
    ("美团", name, day, GH + "meituan-longcat/LongCat-Video", "开源许可",
     "美团 LongCat 仓库记录视频生成模型发布日期，模型卡标注 MIT 许可。", HF + "meituan-longcat/" + name, "视频")
    for name, day in [
        ("LongCat-Video", "2025-10-25"),
        ("LongCat-Video-Avatar", "2025-12-16"),
        ("LongCat-Video-Avatar-1.5", "2026-05-21"),
        ("LongCat-Video-Avatar-1.6", "2026-11-15"),
    ]
] + [
    ("字节跳动", name, day, SEED, "闭源服务",
     "按字节 Seed 视觉智能博客的发布公告日期，未见本次同步分发权重或许可。", "", kind)
    for name, day, kind in [
        ("Seedream 4.0", "2025-09-09", "图像"),
        ("Seedance 1.5 Pro", "2025-12-16", "视频"),
        ("Seedance 2.0", "2026-02-12", "视频"),
        ("Seedream 5.0 Lite", "2026-02-13", "图像"),
        ("Seedream 5.0 Pro", "2026-07-08", "图像"),
        ("Seedance 2.5", "2026-07-31", "视频"),
        ("Seedream 5.5", "2026-11-09", "图像"),
    ]
] + [
    ("小米", name, day, HF + "XiaomiMiMo/" + name + "/commits/main", "开源许可",
     "小米官方权重库首次上传日（北京时间），不代表首次可见时刻。模型卡标注 MIT。", HF + "XiaomiMiMo/" + name, kind)
    for name, day, kind in [
        ("MiMo-VL-7B-RL", "2025-05-30", "视觉理解"),
        ("MiMo-Audio-7B-Instruct", "2025-09-19", "音频"),
        ("MiMo-V2.5-ASR", "2026-04-23", "音频"),
    ]
]
