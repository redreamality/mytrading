GLM_V = "https://github.com/zai-org/GLM-V"
GLM_WEIGHTS = "https://huggingface.co/zai-org/"
DEEPSEEK_WEIGHTS = "https://huggingface.co/deepseek-ai/"

ROWS = [
    ("GLM", name, day, source, "开源许可",
     "按智谱视觉模型官方发布记录，所列模型卡标明 MIT 许可。", GLM_WEIGHTS + name, "视觉理解")
    for name, day, source in [
        ("GLM-4.1V-9B-Thinking", "2025-07-01", GLM_V),
        ("GLM-4.5V", "2025-08-11", GLM_V),
        ("GLM-4.6V", "2025-12-08", "https://z.ai/blog/glm-4.6v"),
    ]
] + [
    ("GLM", "GLM-Image", "2026-01-14", "https://docs.z.ai/release-notes/new-released",
     "开源许可", "智谱版本日志列出图像生成模型上线日期，权重采用 MIT 许可。",
     GLM_WEIGHTS + "GLM-Image", "图像"),
] + [
    ("DeepSeek", name, day, "https://github.com/deepseek-ai/Janus", "开放权重",
     "DeepSeek 统一视觉理解与图像生成模型；模型卡正文规定权重采用 DeepSeek Model License，代码采用 MIT。",
     DEEPSEEK_WEIGHTS + name, "图像")
    for name, day in [
        ("JanusFlow-1.3B", "2024-11-13"),
        ("Janus-Pro-7B", "2025-01-27"),
    ]
] + [
    ("DeepSeek", name, day, "https://github.com/deepseek-ai/DeepSeek-OCR", "开源许可",
     f"DeepSeek 官方仓库记录文档识别模型发布日，模型卡标注 {license_name} 许可。",
     DEEPSEEK_WEIGHTS + name, "视觉理解")
    for name, day, license_name in [
        ("DeepSeek-OCR", "2025-10-20", "MIT"),
        ("DeepSeek-OCR-2", "2026-01-27", "Apache 2.0"),
    ]
]
