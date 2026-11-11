#!/usr/bin/env python3
"""Controlled label taxonomy for the M&A & IPO Watch.

Fact labels are derived from source facts and mechanical rules. Analysis tags
are interpretive and must be supported by the source. Keeping the vocabulary in
one place makes validation, filtering, and rendering consistent.
"""

from __future__ import annotations

from typing import Any

FACT_CHIPS_MAX = 5
ANALYSIS_TAGS_MAX = 2

# canonical subtype -> (Chinese, English)
SUBTYPE_LABELS: dict[str, tuple[str, str]] = {
    "strategic-acquisition": ("战略收购", "strategic acquisition"),
    "merger-of-equals": ("对等合并", "merger of equals"),
    "stake-acquisition": ("股权收购", "stake acquisition"),
    "carve-out": ("分拆剥离", "carve-out / divestiture"),
    "asset-sale": ("资产出售", "asset sale"),
    "acqui-hire": ("人才收购", "acqui-hire"),
    "pe-buyout": ("PE 收购", "PE buyout"),
    "mbo": ("管理层收购", "management buyout"),
    "secondary-sale": ("老股转让", "secondary sale"),
    "tender-offer": ("要约收购", "tender offer"),
    "spac-merger": ("SPAC 合并", "SPAC merger"),
    "reverse-merger": ("借壳上市", "reverse merger"),
    "direct-listing": ("直接上市", "direct listing"),
    "ipo-filing": ("IPO 申报", "IPO filing"),
    "ipo-priced": ("IPO 定价", "IPO pricing"),
    "ipo-debut": ("IPO 首日", "IPO debut"),
    "ipo-withdrawn": ("撤回 IPO", "IPO withdrawal"),
    "shutdown": ("关停", "shutdown"),
    "liquidation": ("清算", "liquidation"),
    "restructuring": ("破产重整", "restructuring"),
    "other": ("其他", "other"),
}

STATUS_LABELS: dict[str, tuple[str, str]] = {
    "rumored": ("传闻", "rumored"),
    "reported": ("据报", "reported"),
    "announced": ("已宣布", "announced"),
    "pending-regulatory": ("待监管", "pending regulatory"),
    "completed": ("已完成", "completed"),
    "terminated": ("已终止", "terminated"),
    "filed": ("已申报", "filed"),
    "priced": ("已定价", "priced"),
    "debuted": ("已上市", "debuted"),
    "withdrawn": ("已撤回", "withdrawn"),
}

MATERIALITY_LABELS: dict[str, str] = {
    "mega": "十亿美元级",
    "major": "重大交易",
    "mid": "中型交易",
    "small": "未披露/小额",
}

REGION_LABELS: dict[str, str] = {
    "bay_area": "湾区",
    "china": "中国",
    "cross_border": "跨境",
    "us_other": "美国其他",
    "europe": "欧洲",
    "other": "其他",
}

COUNTRY_BY_REGION: dict[str, str] = {
    "bay_area": "美国",
    "china": "中国",
    "cross_border": "跨境",
    "us_other": "美国",
    "europe": "欧洲",
    "other": "其他",
}

SECTOR_LABELS: dict[str, str] = {
    "AI/ML": "AI/ML",
    "SaaS/Enterprise": "SaaS/企业服务",
    "Fintech": "金融科技",
    "Healthcare": "医疗健康/生物科技",
    "Consumer/E-commerce": "消费/电商",
    "Semiconductors/Hardware": "半导体/硬件",
    "Cybersecurity": "网络安全",
    "Climate/Energy": "气候/能源",
    "Mobility/Transport": "出行/交通",
    "Media/Gaming": "媒体/游戏",
    "Robotics/Space": "机器人/航天",
    "Other": "其他",
}

SIGNAL_TAGS: tuple[str, ...] = (
    "行业整合",
    "跨界扩张",
    "AI 能力补强",
    "人才争夺",
    "估值信号",
    "监管风险",
    "困境出售",
    "市场进入",
    "纵向整合",
    "资本回收",
)

PEOPLE_SIGNALS: dict[str, str] = {
    "hiring": "招聘",
    "layoff": "裁员",
    "retention": "保留",
    "leadership": "领导层",
    "equity": "股权流动性",
}

HEAT_LABELS: dict[str, str] = {
    "focus": "本期焦点",
    "multi_source": "多源报道",
    "hn_hot": "HN 热议",
}


def materiality_for_value(value_usd: float | None, disclosed: bool) -> str:
    if not disclosed or value_usd is None:
        return "small"
    if value_usd >= 1_000_000_000:
        return "mega"
    if value_usd >= 100_000_000:
        return "major"
    if value_usd >= 10_000_000:
        return "mid"
    return "small"


def infer_signal_tags(item: dict[str, Any]) -> list[str]:
    """Best-effort analysis tags, capped at two.

    These are interpretive. The enriching agent should review and may replace
    them, but it must keep the two-tag cap.
    """
    tags: list[str] = []
    text = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
    section = item.get("section")
    subtype = item.get("subtype", "")
    sector = item.get("sector", "")
    region = item.get("region", "")

    if section == "ma" and value_of(item) >= 1_000_000_000:
        tags.append("行业整合")
    if region == "cross_border":
        tags.append("跨界扩张")
    if sector == "AI/ML" and section in {"ma", "other"}:
        tags.append("AI 能力补强")
    if subtype in {"pe-buyout", "mbo"}:
        tags.append("资本回收")
    if subtype in {"shutdown", "liquidation", "restructuring"}:
        tags.append("困境出售")
    if subtype in {"secondary-sale", "tender-offer"}:
        tags.append("估值信号")
    if any(word in text for word in ("antitrust", "regulator", "cfius", "samr", "反垄断", "监管")):
        tags.append("监管风险")
    if any(word in text for word in ("acqui-hire", "talent", "人才", "团队")):
        tags.append("人才争夺")
    if any(word in text for word in ("market entry", "进入", "expansion into")):
        tags.append("市场进入")
    if any(word in text for word in ("vertical", "纵向", "supply chain")):
        tags.append("纵向整合")

    # de-duplicate, preserve order, cap at two
    seen: list[str] = []
    for tag in tags:
        if tag not in seen:
            seen.append(tag)
    return seen[:ANALYSIS_TAGS_MAX]


def value_of(item: dict[str, Any]) -> float:
    value = item.get("value") or {}
    if not value.get("disclosed"):
        return 0.0
    return float(value.get("usd_est") or 0.0)


def build_labels(item: dict[str, Any]) -> dict[str, Any]:
    """Build the display label object from raw item fields."""
    subtype = item.get("subtype") or "other"
    status = item.get("status") or "announced"
    region = item.get("region") or "other"
    sector = item.get("sector") or "Other"
    value = item.get("value") or {}
    materiality = materiality_for_value(
        value.get("usd_est") if value.get("disclosed") else None,
        bool(value.get("disclosed")),
    )

    subtype_zh, subtype_en = SUBTYPE_LABELS.get(subtype, SUBTYPE_LABELS["other"])
    status_zh, status_en = STATUS_LABELS.get(status, ("已宣布", "announced"))
    country = item.get("country") or COUNTRY_BY_REGION.get(region, "其他")
    if region == "bay_area":
        region_display = "美国 · 湾区"
    elif region == "us_other":
        region_display = "美国 · 其他"
    elif region == "china":
        region_display = "中国"
    elif region == "cross_border":
        region_display = "跨境"
    elif region == "europe":
        region_display = country if country not in {"欧洲", "其他"} else "欧洲"
    else:
        region_display = country if country not in {"其他", ""} else "其他"

    heat: list[str] = []
    hn = item.get("hn") or {}
    if hn.get("points", 0) >= 10 or hn.get("comments", 0) >= 5:
        heat.append("HN 热议")
    if int(item.get("source_count") or 1) >= 3:
        heat.append("多源报道")

    people = item.get("people_signal") or {}
    people_type = people.get("type") if isinstance(people, dict) else None

    return {
        "subtype": subtype_zh,
        "subtype_en": subtype_en,
        "status": status_zh,
        "status_en": status_en,
        "materiality": MATERIALITY_LABELS[materiality],
        "materiality_key": materiality,
        "country": country,
        "region": REGION_LABELS.get(region, "其他"),
        "region_display": region_display,
        "region_key": region,
        "sector": SECTOR_LABELS.get(sector, "其他"),
        "sector_key": sector,
        "signal_tags": infer_signal_tags(item),
        "people_signal": PEOPLE_SIGNALS.get(people_type or "", ""),
        "heat": heat,
    }


def validate_labels(labels: dict[str, Any]) -> None:
    """Raise ValueError if the label object violates the taxonomy."""
    if not isinstance(labels, dict):
        raise ValueError("labels must be an object")
    for key in ("subtype", "status", "materiality", "region", "sector"):
        if not labels.get(key):
            raise ValueError(f"missing label: {key}")
    signal_tags = labels.get("signal_tags") or []
    if len(signal_tags) > ANALYSIS_TAGS_MAX:
        raise ValueError(f"too many analysis tags: {len(signal_tags)}")
    for tag in signal_tags:
        if tag not in SIGNAL_TAGS:
            raise ValueError(f"unknown analysis tag: {tag}")
    if labels.get("people_signal") and labels["people_signal"] not in PEOPLE_SIGNALS.values():
        raise ValueError(f"unknown people signal: {labels['people_signal']}")
