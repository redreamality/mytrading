GOOGLE = "https://blog.google/innovation-and-ai/"
GEMINI = GOOGLE + "models-and-research/gemini-models/"
LABS = GOOGLE + "models-and-research/google-labs/"
AI = GOOGLE + "technology/ai/"
PRODUCT = GOOGLE + "products/"
CHANGELOG = "https://ai.google.dev/gemini-api/docs/changelog"
IO_2024 = PRODUCT + "google-generative-ai-veo-imagen-3/"
IO_2025 = PRODUCT + "generative-media-models-io-2025/"
OPENAI = "https://openai.com/index/"


def _release(name, date, modality, source, channel):
    maker = "OpenAI" if source.startswith(OPENAI) else "Google"
    note = f"{maker} {channel}，未随公告开放模型权重。"
    return maker, name, date, source, "闭源服务", note, "", modality


ROWS = [
    _release("Imagen 3", "2024-05-14", "图像", IO_2024, "宣布通过 ImageFX 提供预览"),
    _release("Veo", "2024-05-14", "视频", IO_2024, "面向部分创作者提供 VideoFX 预览"),
    _release("Veo 2", "2024-12-16", "视频", LABS + "video-image-generation-update-december-2024/",
             "通过 VideoFX 提供新一代视频生成模型"),
    _release("Imagen 4", "2025-05-20", "图像", IO_2025, "在 Gemini 和 ImageFX 推出新模型"),
    _release("Veo 3", "2025-05-20", "视频", IO_2025, "在 Gemini 与 Flow 引入带声音的视频生成"),
    _release("Nano Banana · Gemini 2.5 Flash Image", "2025-08-26", "图像",
             "https://developers.googleblog.com/en/introducing-gemini-2-5-flash-image/",
             "通过 Gemini API 与 AI Studio 提供原版图像生成和编辑模型"),
    _release("Veo 3.1", "2025-10-15", "视频", PRODUCT + "veo-updates-flow/", "在 Flow 推出新版本"),
    _release("Nano Banana Pro · Gemini 3 Pro Image", "2025-11-20", "图像", PRODUCT + "nano-banana-pro/",
             "发布基于 Gemini 3 Pro 的图像生成模型"),
    _release("Lyria 3", "2026-02-18", "音频", PRODUCT + "gemini-app/lyria-3/", "在 Gemini 应用内提供音乐生成"),
    _release("Nano Banana 2 · Gemini 3.1 Flash Image", "2026-02-26", "图像", AI + "nano-banana-2/",
             "通过 Gemini 和 API 推出新一代快速图像模型"),
    _release("Lyria 3 Pro", "2026-03-25", "音频", AI + "lyria-3-pro/", "推出可生成完整曲目的音乐模型"),
    _release("Veo 3.1 Lite", "2026-03-31", "视频", AI + "veo-3-1-lite/", "通过 Gemini API 提供轻量视频模型"),
    _release("Gemini Omni", "2026-05-19", "视频", GEMINI + "gemini-omni/", "发布多模态视频生成与编辑模型"),
    _release("Nano Banana 2 Lite", "2026-06-30", "图像", GEMINI + "gemini-omni-flash-nano-banana-2-lite/",
             "面向开发者推出轻量图像生成模型"),
    _release("Lyria 3.5", "2026-07-29", "音频", LABS + "lyria-3-5/", "在 Flow Music 发布音乐生成模型"),
    _release("Nano Banana 2.1", "2026-10-06", "图像", CHANGELOG + "#10-06-2026",
             "宣布该图像模型在 Gemini API 正式可用"),
    _release("Nano Banana 3", "2026-12-08", "图像", GEMINI + "nano-banana-3/", "发布新一代图像模型"),
    _release("DALL·E 3", "2023-09-20", "图像", OPENAI + "dall-e-3/", "公布研究预览和 ChatGPT 提供计划"),
    _release("Sora · 研究预览", "2024-02-15", "视频", OPENAI + "video-generation-models-as-world-simulators/",
             "披露首版视频生成研究模型，限受邀测试"),
    _release("Sora Turbo", "2024-12-09", "视频", OPENAI + "sora-is-here/", "向订阅用户提供加速版模型"),
    _release("GPT-4o Transcribe / Mini TTS", "2025-03-20", "音频",
             OPENAI + "introducing-our-next-generation-audio-models/", "在 API 推出语音转写与合成模型"),
    _release("GPT-4o 原生图像生成", "2025-03-25", "图像", OPENAI + "introducing-4o-image-generation/",
             "推出原生图像生成能力，与 2024 年 GPT-4o 通用模型首发分列"),
    _release("GPT Image 1", "2025-04-23", "图像", OPENAI + "image-generation-api/",
             "以 gpt-image-1 命名上线开发者 API，沿用 3 月 ChatGPT 图像模型"),
    _release("GPT-Realtime", "2025-08-28", "音频", OPENAI + "introducing-gpt-realtime/",
             "发布实时语音对话模型及正式版 API"),
    _release("Sora 2 / Pro", "2025-09-30", "视频", OPENAI + "sora-2/", "提供同步生成音视频的新模型"),
    _release("GPT Image 1.5", "2025-12-16", "图像", OPENAI + "new-chatgpt-images-is-here/",
             "在 ChatGPT 和 API 推出新图像模型"),
    _release("ChatGPT Images 2.0", "2026-04-21", "图像", OPENAI + "introducing-chatgpt-images-2-0/",
             "在 ChatGPT 和 API 发布第二代模型"),
    _release("ChatGPT Images 2.5", "2026-09-08", "图像", OPENAI + "introducing-chatgpt-images-2-5/",
             "发布新版图像生成服务"),
    _release("Images 2.6", "2026-11-04", "图像", OPENAI + "introducing-images-2-6/",
             "发布新版图像生成服务"),
]
