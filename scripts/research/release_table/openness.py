from typing import NamedTuple


class Opening(NamedTuple):
    date: str
    source: str


MINIMAX = {
    "M2.5": Opening("2026-02-13", "https://www.nbd.com.cn/articles/2026-02-15/4263540.html"),
    "M2.7": Opening("2026-04-12", "https://www.minimax.cn/news/昇腾0day支持minimaxm27共同开启模型自我进化新范式"),
    "M3": Opening("2026-06-12", "https://www.huaweicloud.com/partners/support/news/20260615.html"),
    "M3.1-Flash": Opening("2026-10-23", "https://www.hiascend.com/activities/dynamic-news/813"),
}
GLM_MIT = {"GLM-4.5", "GLM-4.6", "GLM-4.7", "GLM-5", "GLM-5.1", "GLM-5.2", "GLM-5.3-Flash"}
DEEPSEEK_MIT = {
    "R1": "250120", "R1-0528": "250528", "V3.1": "250821", "V3.1-Terminus": "250922",
    "V3.2-Exp": "250929", "V3.2": "251201", "V4": "260424",
    "V4.1-Flash": "260910", "V4.1-Flash-1017": "261017",
}


def classify(e):
    maker, model = e["maker"], e["model"]

    def record(status, note, source=None):
        return dict(status=status, note=note, source=source or e["source"])

    if model == "gpt-oss":
        return record("开源许可", "20B 和 120B 权重均按 Apache 2.0 许可发布。")
    if maker in {"Anthropic", "Gemini", "OpenAI"} and not e["weights"]:
        return record("闭源服务", "该版本以专有产品或托管服务发布，未随公告提供公开下载的模型权重。")

    # 按当时能否获得权重归类。后续模型卡只能佐证许可，不能单独证明首发日开放。
    if maker == "MiniMax":
        if model in MINIMAX:
            date, source = MINIMAX[model]
            if e["date"] < date:
                return record("尚未开放", f"首发日早于权重开放日（{date}）。", source)
            return record("开放权重", f"{date} 开放权重，适用 MiniMax 自定义许可。", source)
        if model == "M4":
            return record("尚未开放", "首发已披露推理部署，权重计划在后续数周内开放。")
        if model == "M1":
            return record("开源许可", "M1 的 40K 和 80K 版均开放权重，许可为 Apache 2.0。", e["weights"])
        if model == "M2":
            return record("开放权重", "官方公告确认同步开放权重，适用自定义许可。",
                          "https://www.minimax.cn/news/minimax-m2")
        if model == "M2.1":
            source = "https://www.minimax.io/blog/minimax-m21"
            if e["date"] == "2025-12-22":
                return record("尚未开放", "按公开公告计，12 月 22 日仅见 API 发布记录。标注 23 日的博客列出权重，"
                              "早期仓库提交不能证明当时可下载。", source)
            if e["date"] >= "2025-12-26":
                return record("开放权重", "官方仓库已有公开使用记录；修改版 MIT 要求商业界面展示模型名。",
                              "https://github.com/MiniMax-AI/MiniMax-M2.1/blob/main/LICENSE")
        if model == "Text-01/VL-01":
            return record("开放权重", "文本和视觉版本均提供权重，需遵守单独的模型许可。",
                          "https://github.com/MiniMax-AI/MiniMax-01")

    if maker == "GLM":
        blog = "https://z.ai/blog/" + model.lower()
        if model == "GLM-5.4":
            return record("尚未开放", "官方计划在完成安全加固后开放权重。", blog)
        if model == "GLM-5.3":
            return record("尚未开放", "官方首发时预计约两周后开放权重。", blog)
        if model in GLM_MIT:
            return record("开源许可", "官方发布可下载的权重，模型卡标注 MIT 许可。", blog)
        if model == "GLM-4-9B 开放权重":
            return record("开放权重", "9B 版模型权重适用 GLM 专用许可，区别于代码许可。", e["weights"])

    if maker == "DeepSeek":
        if model in DEEPSEEK_MIT:
            url = "https://api-docs.deepseek.com/news/news" + DEEPSEEK_MIT[model] + "/"
            return record("开源许可", "发布公告提供公开权重，主模型权重采用 MIT 许可。", url)
        if model in {"V3-0324", "V4-Flash", "V4-Pro-GA"}:
            return record("开源许可", "官方仓库当日已有权重上传与公开互动记录，模型卡标注 MIT 许可。",
                          e["weights"] + "/commits/main")
        if model == "V4-Flash-Vision-Exp":
            if e["date"] == "2026-08-21":
                return record("尚未开放", "8 月 21 日公告发布多模态 API。官方权重仓库在 8 月 31 日才提交 MIT 许可及模型。",
                              "https://api-docs.deepseek.com/news/news260821/")
            if e["date"] >= "2026-08-31":
                return record("开源许可", "8 月 31 日官方权重仓库发布模型及 MIT 许可。", e["weights"] + "/commits/main")
        if model in {"V2", "V2.5", "V3"}:
            return record("开放权重", "开放权重，适用独立的 DeepSeek 模型许可。", e["weights"])
        if model == "R1 / V3 / V2":
            return record("开放权重", "适配时三款权重均可下载。R1 为 MIT，V3 和 V2 采用专用许可。")

    raise ValueError(f"缺少事件日开放状态：{maker} / {model} / {e['date']}")
