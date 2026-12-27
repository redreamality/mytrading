from model_notice_returns import LINKS

# 上市公司披露的是整机合作，不能据此给某个模型分配收入。
STOCKS = [
    ("002261", "拓维信息", "CN", "2024-08-20", "半年报披露为华为昇腾整机首批合作伙伴。",
     "https://static.cninfo.com.cn/finalpage/2024-08-20/1220912607.PDF#page=11"),
    ("000034", "神州数码", "CN", "2023-07-06", "神州鲲泰发布采用昇腾 910 的训练服务器。",
     "https://www.digitalchina.com/aboutus/news/details393.html"),
    ("002152", "广电运通", "CN", "2024-08-30", "控股子公司广电五舟为昇腾服务器整机战略伙伴。",
     "https://static.cninfo.com.cn/finalpage/2024-08-30/1221055331.PDF#page=12"),
    ("hk00100", "MiniMax", "HK"),
    ("hk02513", "智谱", "HK"),
    ("usAMZN.OQ", "亚马逊", "US"),
    ("usMSFT.OQ", "微软", "US"),
    ("usGOOGL.OQ", "Alphabet", "US"),
    ("usAVGO.OQ", "博通", "US"),
    ("usNVDA.OQ", "英伟达", "US"),
]
AWS = "https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-bedrock-adds-support-six-open-weights-models/"
LINK_EVIDENCE = {
    "usMSFT.OQ": ("Azure 合作", "https://openai.com/index/microsoft-invests-in-and-partners-with-openai/"),
    "usAMZN.OQ": ("Bedrock 分发渠道，按厂商匹配，不代表每个版本均已上架", AWS),
    "usAVGO.OQ": ("Google TPU 合作", "https://www.sec.gov/Archives/edgar/data/1730168/000119312526144028/d87999d8k.htm"),
    "usNVDA.OQ": ("训练硬件，按厂商匹配", "https://arxiv.org/abs/2405.04434"),
}
ASC = "https://www.hiascend.com/activities/dynamic-news/"
CLOUD = "https://www.huaweicloud.com/"
MM = "https://www.minimax.cn/news/"
EXTRA = [
    ("2025-02-05", "DeepSeek", "R1 / V3 / V2", "昇腾适配", "华为云社区披露模型已于 2 月 4 日上线。",
     "https://bbs.huaweicloud.com/blogs/446397"),
    ("2026-02-14", "MiniMax", "M2.5", "昇腾适配", "2 月 13 日开放权重，华为计算 14 日宣布适配。来源为 15 日转述。",
     "https://www.nbd.com.cn/articles/2026-02-15/4263540.html"),
    ("2026-04-12", "MiniMax", "M2.7", "开放及适配", "开放权重，昇腾 Atlas 800 A3、800I A2 同日支持。",
     MM + "昇腾0day支持minimaxm27共同开启模型自我进化新范式"),
    ("2026-06-15", "MiniMax", "M3", "昇腾适配", "华为云发文确认 6 月 12 日开放权重时完成适配。按发文日列示。",
     CLOUD + "partners/support/news/20260615.html"),
    ("2026-10-28", "MiniMax", "M3.1-Flash", "昇腾适配", "昇腾社区发文介绍部署；权重已于 10 月 23 日开放。",
     ASC + "813"),
    ("2026-02-13", "MiniMax", "M2.5", "权重开放", "开放权重。日期据后续报道，适配另列。",
     "https://www.nbd.com.cn/articles/2026-02-15/4263540.html"),
    ("2026-06-12", "MiniMax", "M3", "权重开放", "开放权重。适配以华为云后续发文日期列示。",
     CLOUD + "partners/support/news/20260615.html"),
    ("2026-10-23", "MiniMax", "M3.1-Flash", "权重开放", "开放权重。适配以昇腾社区后续发文日期列示。",
     ASC + "813"),
]
DISCLOSED = {
    ("MiniMax", "M4"): ("首发文章展示华为 950DT 推理表现，权重拟后续开放。",
                       "https://www.minimax.io/blog/m4"),
    ("GLM", "GLM-5"): ("北京时间 2 月 12 日发布，昇腾社区同日披露支持。",
                      ASC + "648"),
    ("DeepSeek", "V4"): ("华为云披露 DeepSeek V4 开源及昇腾适配。",
                        CLOUD + "news/2026/20260424172129152.html"),
}


def weights(e):
    maker, model = e["maker"], e["model"]
    host = "https://huggingface.co/"
    if maker == "MiniMax" and model != "M4":
        code = {"Text-01/VL-01": "Text-01", "M1": "M1-80k"}.get(model, model)
        return host + "MiniMaxAI/MiniMax-" + code
    if maker == "GLM" and model != "GLM-5.4":
        return host + "zai-org/" + ("glm-4-9b" if model.startswith("GLM-4-9B") else model)
    if maker == "DeepSeek":
        alias = {"V4": "V4-Pro", "V4-Flash": "V4-Flash-0731", "V4-Pro-GA": "V4-Pro-0813"}
        return host + "deepseek-ai/DeepSeek-" + alias.get(model, model.split(" / ")[0])
    if model == "gpt-oss":
        return e["source"]
    return ""


def relations(e):
    result = {}
    if e.get("ascend"):
        for symbol, _, market, *detail in STOCKS:
            if market == "CN" and e["date"] >= detail[0]:
                result[symbol] = detail[1:]
    for symbol, start in LINKS.get(e["maker"], []):
        if start > e["date"]:
            continue
        info = LINK_EVIDENCE.get(symbol, ("模型发行方", e["source"]))
        if symbol == "usAMZN.OQ" and e["maker"] == "Anthropic":
            info = ("AWS 合作", "https://www.anthropic.com/news/anthropic-amazon")
        result[symbol] = info
    return result


def title(e):
    s = e["model"].split(":")[0].split(",")[0]
    for prefix in ("Introducing ", "introducing-", "Hello ", "Google introduces ", "OpenAI "):
        s = s.removeprefix(prefix)
    if e["maker"] == "Anthropic":
        s = s.replace("claude-", "").replace("-and-", " / ").replace("fable-5-mythos", "fable-5 / mythos")
        for a, b in (("3-5", "3.5"), ("3-7", "3.7"), ("2-1", "2.1"), ("4-", "4."), ("5-", "5.")):
            if s[-3:-1] == a or a in ("3-5", "3-7", "2-1"):
                s = s.replace(a, b)
        s = "Claude " + s.replace("-", " ").title()
    return s.replace(" for Agentic Workflows", "").replace(" in the API", "")


def timeline(notices):
    for e in notices:
        e["kind"] = "模型发布"
        e["ascend"] = DISCLOSED.get((e["maker"], e["model"]))
    for date, maker, model, kind, note, source in EXTRA:
        asc = [note, source] if kind != "权重开放" else None
        notices.append(dict(maker=maker, model=model, date=date, utc="", evidence=note,
                            source=source, kind=kind, ascend=asc))
    for e in notices:
        e.update(title=title(e), weights=weights(e), links=relations(e))
    return sorted(notices, key=lambda e: e["date"], reverse=True)
