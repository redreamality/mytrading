LLAMA = "https://github.com/meta-llama/llama-models"
AWS = "https://aws.amazon.com/blogs/aws/"
HUNYUAN = "https://github.com/Tencent-Hunyuan/"
HF = "https://huggingface.co/"
SENSE = "https://sensetime.com/cn/news/"
BAIDU = "https://ernie.baidu.com/research/posts/ernie4.5/"
GOOGLE = "https://blog.google/innovation-and-ai/technology/developers-tools/"
ROWS = [
    ("Meta", "Llama " + name, date, LLAMA, "开放权重",
     "按 Meta 官方版本表的 Launch date。下载需接受相应 Llama 社区许可。", LLAMA)
    for name, date in [
        ("2", "2023-07-18"), ("3", "2024-04-18"), ("3.1", "2024-07-23"),
        ("3.2", "2024-09-25"), ("4 Scout / Maverick", "2025-04-05"),
    ]
]
ROWS += [
    ("Meta", "Llama 3.3", "2024-12-06", HF+"meta-llama/Llama-3.3-70B-Instruct",
     "开放权重", "按 3.3 社区许可的 Release Date（12 月 6 日）；Meta 仓库总表标注为 12 月 4 日。",
     HF+"meta-llama/Llama-3.3-70B-Instruct"),
    ("腾讯", "混元 Hunyuan-Large", "2024-11-05", HUNYUAN + "Tencent-Hunyuan-Large",
     "开放权重", "官方仓库记录 A52B 预训练及指令版开放，适用腾讯混元许可。",
     HF+"tencent/Tencent-Hunyuan-Large/tree/main/Hunyuan-A52B-Instruct"),
    ("腾讯", "混元 Hunyuan-A13B", "2025-06-27", HUNYUAN + "Hunyuan-A13B",
     "开放权重", "许可和英文公告均记 6 月 27 日，中文 README 早一天。使用混元社区许可。", HF+"tencent/Hunyuan-A13B-Instruct"),
    ("腾讯", "混元 Hy3 Preview", "2026-04-23", HF+"tencent/Hy3-preview",
     "开放权重", "官方模型卡记录预览版按 Tencent Hy 社区许可开放。", HF+"tencent/Hy3-preview"),
    ("百度", "文心 ERNIE 4.5 权重开放", "2025-06-30", BAIDU,
     "开源许可", "官方公告开放 10 个模型变体，Apache 2.0。", "https://github.com/PaddlePaddle/ERNIE"),
    ("百度", "文心 ERNIE 5.1", "2026-05-09", "https://ernie.baidu.com/research/posts/ernie-5.1-0508-release/",
     "闭源服务", "文心官网、AI Studio 上线体验，公告未提供权重。", ""),
    ("百度", "文心 ERNIE 5.5 Flash Preview", "2026-11-11", "https://ernie.baidu.com/release/ernie-5-5-flash-preview/",
     "尚未开放", "千帆 API 上线，预告后续按 Apache 2.0 开放。", ""),
    ("商汤", "日日新 SenseNova 6.8 Flash", "2026-11-02", SENSE+"sensenova-6-8-flash-release-20261103-1421",
     "闭源服务", "正式版上线服务，本次未公布权重。", ""),
    ("商汤", "日日新 SenseNova U1.5", "2026-08-20", "https://github.com/OpenSenseNova/SenseNova-U1",
     "开源许可", "官方仓库记录 U1.5 发布，8B MoT 模型卡为 Apache 2.0。", HF+"sensenova/SenseNova-U1.5-8B-MoT"),
    ("商汤", "日日新 SenseNova U1.6", "2026-11-24", SENSE+"sensenova-u1-6-open-source-20261124-1152",
     "开源许可", "官方宣布发布并开放权重，8B MoT 模型卡为 Apache 2.0。", HF+"sensenova/SenseNova-U1.6-8B-MoT"),
    ("亚马逊", "Amazon Nova Micro / Lite / Pro", "2024-12-03",
     AWS+"introducing-amazon-nova-frontier-intelligence-and-industry-leading-price-performance/",
     "闭源服务", "通过 Bedrock 提供服务。", ""),
    ("亚马逊", "Amazon Nova 2 Lite", "2025-12-02",
     AWS+"introducing-amazon-nova-2-lite-a-fast-cost-effective-reasoning-model/",
     "闭源服务", "通过 Bedrock 提供推理服务。", ""),
    ("Google", "Gemma 2", "2024-06-27", GOOGLE+"google-gemma-2/",
     "开放权重", "9B、27B 开放权重，适用 Gemma 条款。", HF+"google/gemma-2-9b"),
    ("Google", "Gemma 3", "2025-03-12", GOOGLE+"gemma-3/",
     "开放权重", "1B 至 27B 开放权重，适用 Gemma 条款。", HF+"google/gemma-3-27b-it"),
]
