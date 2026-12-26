from .china_media import ROWS as CHINA
from .evidence import relations
from .feedback_global import ROWS as FEEDBACK_GLOBAL
from .feedback_models import ROWS as FEEDBACK_MODELS
from .google_media import ROWS as GLOBAL
from .independent_models import ROWS as INDEPENDENT
from .issuer_models import ROWS as ISSUERS
from .mimo_longcat import ROWS as MOBILE
from .qwen import ROWS as QWEN
from .signals import FIRST_DAY
from .video_media import ROWS as VIDEO
from .vision_media import ROWS as VISION

LISTINGS = [
    ("hk09988", "阿里巴巴", "HK"), ("hk01810", "小米", "HK"), ("hk03690", "美团", "HK"),
    ("hk00700", "腾讯", "HK"), ("hk09888", "百度", "HK"), ("hk00020", "商汤", "HK"),
    ("hk01024", "快手", "HK"), ("usMETA.OQ", "Meta", "US"),
]
ISSUER = {name: sym for sym, name, _ in LISTINGS}
ISSUER.update({"亚马逊": "usAMZN.OQ", "Google": "usGOOGL.OQ"})
ASCEND = {
    **FIRST_DAY,
    "MiniMax H3 权重开放": ("昇腾社区同日披露 H3 支持 Atlas 800 A3 / A2。",
                       "https://www.hiascend.com/activities/dynamic-news/755"),
    "Qwen-72B": ("官方仓库同步披露昇腾 910 支持。", "https://github.com/QwenLM/Qwen"),
    "LongCat-2.0 权重开放": ("7 月 6 日报道昇腾 A2 推理适配。", "https://www.caixin.com/2026-07-06/102461482.html"),
}


def records():
    general = QWEN + MOBILE + ISSUERS + INDEPENDENT + FEEDBACK_GLOBAL + FEEDBACK_MODELS
    for maker, model, date, source, status, note, weights, *utc in general:
        yield maker, model, date, source, status, note, weights, utc[0] if utc else "", "通用"
    for *fields, modality in CHINA + GLOBAL + VIDEO + VISION:
        yield *fields, "", modality


def additions():
    for maker, model, date, source, status, note, weights, utc, modality in records():
        kind = "权重开放" if model.endswith(("权重开放", "基座权重")) else "模型发布"
        asc = ASCEND.get(model)
        if asc and kind == "权重开放":
            kind = "开放及适配"
        links = relations(dict(ascend=asc, date=date, maker=maker, source=source))
        if maker in ISSUER:
            links[ISSUER[maker]] = ("模型发行方", source)
        yield dict(maker=maker, model=model, title=model.removesuffix(" 权重开放"), date=date,
                   utc=utc, source=source, evidence=note, kind=kind, weights=weights, modality=modality,
                   evening_cn=model=="LongCat-2.5 权重开放", ascend=asc, links=links,
                   openness=dict(status=status, source=source, note=note))
