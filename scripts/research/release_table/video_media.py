MM = "https://www.minimax.cn/"
HF = "https://huggingface.co/MiniMaxAI/MiniMax-"
LOG = "https://platform.minimax.io/docs/release-notes/models"
KS = "https://ir.kuaishou.com/"
HISTORY = KS + "static-files/1561a9ec-6131-4d2d-81a7-b220c8520c25#page=9"
KS_CN = KS + "zh-hans/news-releases/news-release-details/"
KS_EN = KS + "news-releases/news-release-details/"


def _service(name, date, media, feature, source=LOG):
    note = f"MiniMax 开放平台上线{feature}，公告未提供模型权重。"
    return ("MiniMax", name, date, source, "闭源服务", note, "", media)


def _kling(name, date, source, feature, media="视频"):
    note = f"快手{feature}。通过可灵平台提供服务，未发布权重。"
    return ("快手", name, date, source, "闭源服务", note, "", media)


ROWS = [
    _service("Hailuo T2V-01 / I2V-01 Director", "2025-02-11", "视频", "支持镜头控制的文生与图生视频服务"),
    _service("Image-01", "2025-02-15", "图像", "多尺寸文生图服务"),
    _service("Hailuo 02", "2025-06-18", "视频", "支持 1080p 和最长 10 秒输出的海螺视频服务"),
    _service("Hailuo 2.3 / 2.3 Fast", "2025-10-28", "视频", "海螺标准及快速视频服务",
             MM + "news/minimax-hailuo-23"),
    ("MiniMax", "MiniMax H3", "2026-07-31", MM + "blog/minimax-h3", "尚未开放",
     "MiniMax 发布通用音视频生成模型，支持最长 15 秒 2K 视频。基础权重于 8 月 3 日开放。", "", "视频"),
    ("MiniMax", "MiniMax H3 权重开放", "2026-08-03", MM + "news/minimax-h3-open-source", "开放权重",
     "MiniMax 按 H3 社区许可开放两套 768p 基础权重，官方上下文编排和 2K 再生成仍为托管 API。", HF + "H3", "视频"),
    ("MiniMax", "MiniMax H3-Image", "2026-11-10", MM + "blog/minimax-h3-image", "开放权重",
     "MiniMax 同日发布 4K 图像生成与编辑模型并开放权重，适用 H3-Image 社区许可。", HF + "H3-Image", "图像"),
    _service("Speech-02 Turbo / HD", "2025-04-02", "音频", "两档语音合成服务"),
    _service("Speech 2.5", "2025-08-06", "音频", "多语种语音合成服务，按平台发布日志计日"),
    _service("Speech 2.6", "2025-10-29", "音频", "低延迟语音合成服务"),
    _service("Speech 2.8", "2026-01-23", "音频", "支持自然语气标签的语音服务", MM + "news/minimax-speech-28"),
    _service("Music 1.5 Beta", "2025-06-20", "音频", "支持歌词与音乐提示词的创作测试服务"),
    _service("Music 1.5", "2025-09-11", "音频", "最长 4 分钟的歌曲生成服务"),
    _service("Music 2.0", "2025-10-29", "音频", "增强情感表达的音乐生成服务"),
    _service("Music 2.5", "2026-01-16", "音频", "歌曲段落控制服务，按平台发布日志计日"),
    _service("Music 2.5+", "2026-03-04", "音频", "纯音乐创作服务", MM + "news/music-25-解锁纯音乐突破风格边界"),
    _service("Music 2.6", "2026-04-10", "音频", "支持翻唱和风格重构的服务", MM + "news/music-26"),
    ("MiniMax", "Music 3.0", "2026-07-16", LOG, "尚未开放",
     "MiniMax 平台发布日志记载 7 月 16 日上线音乐生成服务，开放权重的技术公告于 8 月 13 日发布。", "", "音频"),
    ("MiniMax", "Music 3.0 权重开放", "2026-08-13", MM + "blog/minimax-music-3-0-cn", "开放权重",
     "MiniMax 发布开放权重技术公告，可本地部署；未确认宽松许可。", HF + "Music3", "音频"),
    _kling("可灵 Kling 1.0", "2024-06-06", HISTORY, "首次开放文生视频测试"),
    _kling("可灵 Kling 1.5", "2024-09-19", HISTORY, "升级动态表现与视频画质"),
    _kling("可图 1.5", "2024-12-19", HISTORY, "更新图像生成与人像表现", "图像"),
    _kling("可灵 Kling 1.6", "2024-12-22", HISTORY, "企业社会责任报告列 12 月 22 日为 1.6 发布日"),
    _kling("可灵 Kling 2.0", "2025-04-15", HISTORY, "面向全球推出 2.0 视频模型"),
    _kling("可图 2.0", "2025-04-15", HISTORY, "同时发布可图 2.0 图像模型", "图像"),
    _kling("可灵 Kling 2.5 Turbo", "2025-09-23", KS_CN + "kelingai-25-turboshipinmoxingshangxian/",
           "9 月 26 日公告确认 23 日推出文生及图生视频升级"),
    _kling("可灵 Kling O1", "2025-12-01",
           KS_EN + "kling-o1-launches-worlds-first-unified-multimodal-video-model-0/",
           "12 月 2 日公告确认 1 日发布多模态视频生成、编辑一体模型"),
    _kling("可灵 Kling 2.6", "2025-12-03", KS_CN + "keling26moxingtuichuyinhuatongchunengli/",
           "12 月 5 日公告确认 3 日上线同步音画生成"),
    _kling("可灵视频 Kling 3.0 / Omni", "2026-02-05", KS_CN + "keling30xiliemoxingquanmianshangxian/",
           "正式向全球上线视频 3.0 系列"),
    _kling("可灵图片 Kling 3.0 / Omni", "2026-02-05", KS_CN + "keling30xiliemoxingquanmianshangxian/",
           "同步发布图片 3.0 和图片 3.0 Omni", "图像"),
    _kling("可灵 Kling 4.0", "2026-10-15", KS_CN + "kelingaixinyidaimoxingklin1g-40zhengshishangxian/",
           "10 月 17 日公告确认 15 日正式上线，不含 9 月 Flash 限量测试"),
]
