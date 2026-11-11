#!/usr/bin/env python3
"""Process raw deal news into a semi-structured brief for agent enrichment.

Usage:
    python3 process_deals.py raw.json -o semi.json
    python3 process_deals.py raw.json -o semi.json --no-images
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from company_aliases import ALIASES, color_for, company_hq, extract_company_guess, find_known_company, monogram
from labels import COUNTRY_BY_REGION, SUBTYPE_LABELS, build_labels, validate_labels
from media import build_media

# ── Text helpers ──────────────────────────────────────────────────────────

TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "mc_cid", "mc_eid"}


def canonical_url(url: str) -> str:
    try:
        p = urlparse(url)
        query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k.lower() not in TRACKING_PARAMS]
        path = p.path.rstrip("/") or "/"
        return urlunparse((p.scheme.lower(), p.netloc.lower(), path, "", urlencode(query), ""))
    except Exception:
        return url


def normalize_title(title: str) -> str:
    title = (title or "").lower()
    title = re.sub(r"\s+[-|–—]\s+[^-|–—]{2,50}$", "", title)
    title = re.sub(r"[^\w\u4e00-\u9fff]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()


def title_similar(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_title(a), normalize_title(b)).ratio()


_STOP_TOKENS = {
    "the", "this", "that", "with", "from", "into", "over", "after", "before",
    "merger", "acquisition", "acquires", "acquire", "deal", "takeover", "buyout",
    "billion", "million", "company", "inc", "corp", "ltd", "group", "shares",
    "stock", "price", "prices", "market", "business", "global", "report",
}


def shared_token(a: str, b: str) -> bool:
    wa = {w for w in re.findall(r"[a-z]{4,}", normalize_title(a)) if w not in _STOP_TOKENS}
    wb = {w for w in re.findall(r"[a-z]{4,}", normalize_title(b)) if w not in _STOP_TOKENS}
    return bool(wa & wb)


def has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text or ""))


def strip_suffix(title: str) -> str:
    return re.sub(r"\s+[-|–—]\s+[^-|–—]{2,50}$", "", title or "").strip()


def money(n: float | None) -> str:
    if n is None:
        return "未披露"
    if n >= 1_000_000_000:
        return f"${n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"${n / 1_000_000:.0f}M"
    if n >= 1_000:
        return f"${n / 1_000:.0f}K"
    return f"${n:.0f}"


def value_text(value: dict[str, Any]) -> str:
    if not value.get("disclosed"):
        return "未披露"
    cur = value.get("currency", "USD")
    amount = value.get("amount")
    if amount is None:
        return "未披露"
    if cur == "CNY":
        if amount >= 100_000_000:
            return f"{amount / 100_000_000:.1f}亿元"
        if amount >= 10_000:
            return f"{amount / 10_000:.0f}万元"
        return f"{amount:.0f}元"
    sym = {"USD": "$", "EUR": "€", "GBP": "£", "HKD": "HK$"}.get(cur, "")
    if amount >= 1_000_000_000:
        return f"{sym}{amount / 1_000_000_000:.1f}B"
    if amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:.0f}M"
    return f"{sym}{amount:.0f}"


# ── Value parsing ─────────────────────────────────────────────────────────

STATIC_FX = {"USD": 1.0, "CNY": 0.138, "EUR": 1.08, "GBP": 1.27, "HKD": 0.128, "KRW": 0.00073}

VALUE_RE = re.compile(
    r"(?P<sign>US\$|\$|USD|美元|人民币|RMB|CNY|KRW|₩|¥|￥|€|EUR|£|GBP|HK\$|港元|港币)?\s*"
    r"(?P<num>\d[\d,.]*)\s*"
    r"(?P<unit>billion|million|bn|mn|b|m|亿|万)?(?![A-Za-z])\s*"
    r"(?P<cur2>美元|港元|港币|人民币|韩元|원|won|元)?",
    re.I,
)

# Contexts where a number is not a deal value. For IPO amount-raised parsing,
# 募资/融资 are allowed; for M&A they are usually fund sizes or funding rounds.
DEAL_SKIP = (
    "营收", "收入", "市值", "估值", "预测", "预计", "目标价", "亏损", "净利", "利润",
    "募资", "融资", "基金", "回购", "贷款", "债券", "不良资产", "债权", "清算",
    "空单", "多单", "爆仓", "罚款", "交易额", "成交额", "gmv", "revenue", "valuation",
    "market cap", "fund", "fundraising", "buyback", "loan", "bond", "liquidation",
    "forecast", "target price", "net loss", "profit", "values itself", "worth", "stakes",
    "convertible note", "repayment", "debt", "note", "assets", "pipe",
    "raise", "raising", "funding", "financing", "arranges", "round", "bridge", "增资",
    "market for", "market value", "pre-ipo stock", "pipeline",
    "monthly active users", "mau", "value the unit at", "value it up to", "slows",
)
IPO_SKIP = (
    "市值", "估值", "预测", "预计", "目标", "亏损", "净利", "利润", "清算",
    "空单", "多单", "爆仓", "罚款", "交易额", "成交额", "gmv", "revenue",
    "valuation", "market cap", "liquidation", "forecast", "target price",
    "net loss", "profit", "投资", "追投", "认购", "持股", "invest",
    "values itself", "worth", "stakes", "valued", "market for", "market value",
    "pre-ipo stock", "pipeline", "monthly active users", "mau",
    "value the unit at", "value it up to", "slows",
)


def _has_skip(window: str, words: tuple[str, ...]) -> bool:
    for word in words:
        if re.search(r"[A-Za-z]", word):
            if re.search(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", window, re.I):
                return True
        elif word in window:
            return True
    return False


def _to_float(text: str) -> float:
    text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        # Malformed values such as version strings ("1.0.63") should not abort
        # the whole batch; take the leading numeric part.
        m = re.match(r"\d+(?:\.\d+)?", text)
        return float(m.group(0)) if m else 0.0


def parse_value(text: str, purpose: str = "deal") -> dict[str, Any]:
    text = text or ""
    if re.search(r"(undisclosed|undisclosed terms|未披露)", text, re.I):
        return {"amount": None, "currency": "USD", "usd_est": None, "disclosed": False, "qualifier": None}
    best = None
    if purpose == "ipo":
        skip_words = IPO_SKIP
    elif purpose == "valuation":
        skip_words = ("市值", "market cap", "营收", "revenue", "预测", "forecast")
    else:
        skip_words = DEAL_SKIP
    for m in VALUE_RE.finditer(text):
        num = m.group("num")
        if num.count(".") > 1:
            continue
        unit = (m.group("unit") or "").lower()
        sign = (m.group("sign") or "").lower()
        cur2 = (m.group("cur2") or "").lower()
        # ignore years, percentages, and frequencies (e.g. 800MHz spectrum)
        after = text[m.end():m.end() + 4].lower()
        if re.fullmatch(r"(19|20)\d{2}", num) or text[m.end():m.end() + 1] == "%":
            continue
        if "hz" in after or after.startswith("ghz") or after.startswith("mhz"):
            continue
        value = _to_float(num)
        if unit in ("billion", "bn", "b"):
            value *= 1_000_000_000
        elif unit in ("million", "mn", "m"):
            value *= 1_000_000
        elif unit == "亿":
            value *= 100_000_000
        elif unit == "万":
            value *= 10_000
        if value < 1_000_000:
            continue
        window = text[max(0, m.start() - 48):m.end() + 48].lower()
        if _has_skip(window, skip_words):
            continue
        if "usd" in sign or "美元" in sign or "美元" in cur2 or sign in ("$", "us$"):
            currency = "USD"
        elif "cny" in sign or "rmb" in sign or "人民币" in sign or "人民币" in cur2 or sign in ("¥", "￥") or cur2 == "元":
            currency = "CNY"
        elif "eur" in sign or sign == "€":
            currency = "EUR"
        elif "gbp" in sign or sign == "£":
            currency = "GBP"
        elif "hk" in sign or "港" in sign or "港元" in cur2 or "港币" in cur2:
            currency = "HKD"
        elif "krw" in sign or "₩" in sign or "韩元" in cur2 or "원" in cur2 or "won" in cur2:
            currency = "KRW"
        else:
            # No currency marker: Chinese units imply CNY; otherwise USD.
            currency = "CNY" if (has_cjk(text) or unit in ("亿", "万")) else "USD"
        best = {
            "amount": value,
            "currency": currency,
            "usd_est": value * STATIC_FX[currency],
            "disclosed": True,
            "qualifier": "reported" if "reported" in window or "据报" in window else None,
        }
        break
    if not best:
        return {"amount": None, "currency": "USD", "usd_est": None, "disclosed": False, "qualifier": None}
    return best


# ── Classification ────────────────────────────────────────────────────────

MA_RE = re.compile(r"\b(acqui(?:re|res|red|sition)|merger|merge[ds]?|buyout|takeover|stake|carve-?out|divest(?:iture|s|ed)?|asset sale|purchase|buy|item 2\.01)\b", re.I)
IPO_RE = re.compile(r"\b(ipo|initial public offering|goes public|public listing|direct listing|s-1|f-1|files for ipo|prices ipo|debut|lists?)\b", re.I)
OTHER_RE = re.compile(r"\b(secondary sale|tender offer|private equity|pe buyout|management buyout|mbo|spac|reverse merger|asset sale|acqui-hire|shutdown|shuts? down|winds? down|liquidat(?:e|es|ed|ion)|recapitaliz(?:e|es|ed|ation))\b", re.I)
MA_ZH = re.compile(r"(收购|并购|合并|股权收购|入股|控股|分拆|剥离|资产出售)")
IPO_ZH = re.compile(r"(上市|IPO|首次公开募股|招股书|过会|递表|挂牌|公开发行)")
OTHER_ZH = re.compile(r"(老股转让|要约收购|管理层收购|私募股权|SPAC|借壳上市|资产出售|清算|破产重整|关停)")

NOISE_RE = re.compile(
    r"(?<![A-Za-z])(user acquisition|customer acquisition|talent acquisition|acquisition cost|acquisition fund|"
    r"acquisition award|acquisition program|how to|guide|list of|top \d+|stock analysis|price target|"
    r"should you buy|what is|explained|weekly roundup|daily roundup|market outlook|ipo outlook|"
    r"ipo pipeline|ipo drought|ipo window|market watch|stock movers|price target|"
    r"earnings|quarterly|q[1-4]|financial results|profit|revenue|credit line|"
    r"acquisition cap|fuel acquisition|acquisition spree|acquisition strategy|buying spree|"
    r"acquisition pace|more things that matter|12 more things)(?![A-Za-z])",
    re.I,
)
NOISE_ZH = re.compile(
    r"(用户获取|获客成本|人才招聘|购房|房地产|矿产|石油|天然气|股市分析|股价|目标价|买入评级|"
    r"什么是|如何|为什么|是否|能否|会不会|何去何从|指南|盘点|榜单|排行|周报|日报|汇总|一览|"
    r"前瞻|展望|观察|解读|分析|评论|策略|报告|预测|专题|论坛|研讨会|峰会|白皮书|复盘|十大|回购|"
    r"早新闻|午间新闻|晚间公告|公告速递|一周|本周|今日|连亏|年上市|利润|营收|业绩|财报|"
    r"盘前必读|早盘|收盘|午盘|案例|调查|研究|退潮|评级|研报|点评|快评|晨会|纪要|策略会|"
    r"月报|自律公约|协会印发)"
)
FUND_RE = re.compile(
    r"\b(fund closes?|closes? .*fund|launches? .*fund|raises? .*fund|new fund|growth fund|"
    r"buyout fund|venture fund|private equity fund|dry powder)\b",
    re.I,
)
FUND_ZH = re.compile(r"(基金|募资|募集|落地一只|设立.*基金|完成.*募集|首关|关账|母基金|创投基金|并购基金)")
CRYPTO_RE = re.compile(
    r"\b(bitcoin|btc|ethereum|eth|crypto|cryptocurrency|token|nft|defi|stablecoin|"
    r"binance|coinbase|cex|dex|liquidation cascade|short squeeze)\b",
    re.I,
)
CRYPTO_ZH = re.compile(
    r"(比特币|BTC|以太坊|ETH|加密货币|数字货币|币圈|空单|多单|爆仓|清算强度|清算金额|"
    r"币安|欧易|火币|CEX|DEX|稳定币|NFT|链上|代币)"
)
NON_TECH_RE = re.compile(
    r"(?<![A-Za-z])(real estate|property developer|land parcel|mining|oil|gas|utility|reit|bank|"
    r"credit union|insur(?:ance|er)|industrial|chemical|steel|coal|construction|engineering|"
    r"shipping|airline|airport|railway|water|waste|paper|packaging|beer|brewery|restaurant|"
    r"apparel|textile|cement|glass|hotels?|casino|gaming resort|environmental|waste management|"
    r"bond refinancing|refinery|condo|apartment|residential|commercial real estate|label maker|"
    r"education|psc|public service commission|utility|cnc|machine tool)(?![A-Za-z])",
    re.I,
)
NON_TECH_ENTITIES = (
    "samsung fire", "northwestern energy", "black hills", "gfl environmental",
    "formosa international hotels", "idp education",
)
NON_TECH_ZH = re.compile(
    r"(房地产|地块|楼盘|物业|高速|公路|银行|农商行|不良资产|债权|啤酒|白酒|食品|餐饮|服装|"
    r"纺织|瓷砖|家居|建材|钢铁|煤炭|化工|电力|矿业|石油|天然气|航运|港口|码头|港务|航空|机场|铁路|"
    r"建筑|工程|建工|建设集团|水务|燃气|造纸|包装|酒店|赌场|传统制造|机械|重工|水泥|玻璃|"
    r"零食|鸡蛋|农业|养殖|秋粮|粮食|农产品|青岛港|港口|码头|港务|新材|新材料|化工|光引发剂)"
)
TECH_HINT = re.compile(
    r"(?<![A-Za-z])(ai|artificial intelligence|software|saas|cloud|fintech|biotech|semiconductor|chip|"
    r"internet|platform|data|cyber|robot|autonomous|ev|battery|climate|healthtech|"
    r"e-commerce|marketplace|app|technology|technologies|fusion|quantum)(?![A-Za-z])",
    re.I,
)
TECH_HINT_ZH = re.compile(
    r"(人工智能|AI|大模型|软件|SaaS|云|金融科技|生物医药|生物科技|半导体|芯片|互联网|平台|"
    r"数据|网络安全|机器人|自动驾驶|新能源|电池|气候|医疗|健康|电商|平台|APP|光伏|风电|储能|氢能|太阳能|科技|技术)"
)
IPO_NOISE_ZH = re.compile(r"(上市公司|上市航司|上市银行|A股上市公司|港股上市公司|IPO市场|IPO前瞻|IPO观察|IPO周报|IPO日报|IPO排队|IPO在审|IPO过会率)")
ANALYSIS_RE = re.compile(
    r"^(what|why|how|could|will|should|is|are|can|did|does|who|as|after|before|when|while|ahead of)\b|"
    r"\b(analysis|outlook|preview|recap|takeaways|lessons|opinion|explained|deep dive|"
    r"stock movers|winners and losers|what to know|what it means)\b",
    re.I,
)
PRE_IPO_FINANCING_RE = re.compile(
    r"\b(?:debt|equity|loan|financing|credit)\b.*\b(?:ipo|listing)\b|"
    r"\b(?:ipo|listing)\b.*\b(?:debt|equity|loan|financing|credit)\b",
    re.I,
)
MULTI_DEAL_ZH = re.compile(r"[；;].*(收购|并购|增资|参股|投资|上市)")
MULTI_IPO_RE = re.compile(r"\bipos\b", re.I)
ANALYSIS_ZH = re.compile(r"^(为什么|如何|是否|能否|会不会|什么|谁|盘点|解读|分析|观察|前瞻|展望|复盘|十大)")
FUND_FORMATION_ZH = re.compile(r"(基金.*(落地|设立|募集|首关|关账|备案|成立)|(落地|设立|募集|首关|关账|备案|成立).*基金)")
POST_IPO_RE = re.compile(r"post-ipo\s+(debt|equity|lockup|financing)|post-ipo financing", re.I)
PRODUCT_LAUNCH_ZH = re.compile(r"(新款|车型|手机|发布会|售价|万元起|元起|上市，|上市：|上市！)")
PRODUCT_SHUTDOWN_RE = re.compile(
    r"\b(app|service|product|features?|game|studio|platform)\s+(?:shuts? down|is shutting down|discontinued)\b|"
    r"\bshuts? down\b.{0,40}\b(app|service|product|features?|game|studio|platform)\b",
    re.I,
)


def is_noise(title: str, snippet: str = "") -> bool:
    text = f"{title} {snippet}"
    title = title or ""
    if NOISE_RE.search(title) or NOISE_ZH.search(title):
        return True
    if ANALYSIS_RE.search(title) or ANALYSIS_ZH.search(title):
        return True
    if title.rstrip().endswith(("?", "？")) and not re.search(r"\d", title):
        return True
    if FUND_RE.search(title) or FUND_FORMATION_ZH.search(title):
        return True
    if FUND_ZH.search(title) and not re.search(r"(收购|并购|acquire|acquisition)", title, re.I):
        return True
    if POST_IPO_RE.search(title):
        return True
    if PRE_IPO_FINANCING_RE.search(title) and not re.search(
        r"(files? for ipo|prices? ipo|filed|priced|debuts?|goes public)", title, re.I
    ):
        return True
    if MULTI_DEAL_ZH.search(title):
        return True
    if MULTI_IPO_RE.search(title):
        return True
    if PRODUCT_LAUNCH_ZH.search(title) and not re.search(
        r"(IPO|招股|递表|定价|挂牌|过会|上市首日|开盘|拟上市|申请上市|冲刺上市|"
        r"联交所|纳斯达克|纽交所|科创板|创业板|募资|发行|交易所)",
        title,
    ):
        return True
    if PRODUCT_SHUTDOWN_RE.search(title):
        return True
    if CRYPTO_RE.search(text) or CRYPTO_ZH.search(text):
        return True
    if IPO_NOISE_ZH.search(title) and not re.search(r"(IPO|递表|招股|定价|挂牌|过会|上市首日|开盘|拟上市|申请上市|冲刺上市)", title):
        return True
    return False


def is_non_tech(title: str, snippet: str = "") -> bool:
    low = (title or "").lower()
    if any(entity in low for entity in NON_TECH_ENTITIES):
        return True
    # A specific non-tech term in the headline (电力, 化工, Hotels) wins over a
    # generic "科技" or "energy" tech hint. This keeps utilities and chemical
    # deals out of a tech/growth brief.
    if NON_TECH_RE.search(title) or NON_TECH_ZH.search(title):
        return True
    if TECH_HINT.search(title) or TECH_HINT_ZH.search(title):
        return False
    if NON_TECH_RE.search(snippet) or NON_TECH_ZH.search(snippet):
        return True
    return False


TECH_SECTORS = {
    "AI/ML", "SaaS/Enterprise", "Fintech", "Healthcare", "Semiconductors/Hardware",
    "Cybersecurity", "Climate/Energy", "Mobility/Transport", "Media/Gaming", "Robotics/Space",
}

CHINA_COMPANY_NAMES = {
    "字节跳动", "bytedance", "抖音", "tiktok", "阿里巴巴", "alibaba", "淘宝", "天猫",
    "蚂蚁集团", "ant group", "支付宝", "腾讯", "tencent", "微信", "wechat", "京东", "jd.com",
    "京东物流", "拼多多", "pinduoduo", "temu", "美团", "meituan", "小米", "xiaomi",
    "华为", "huawei", "荣耀", "honor", "百度", "baidu", "滴滴", "didi", "网易", "netease",
    "哔哩哔哩", "bilibili", "快手", "kuaishou", "微博", "weibo", "知乎", "zhihu",
    "小红书", "xiaohongshu", "得物", "dewu", "shein", "希音", "菜鸟", "cainiao",
    "顺丰", "中通", "圆通", "申通", "韵达", "极兔", "携程", "ctrip", "去哪儿", "qunar",
    "唯品会", "苏宁", "国美", "米哈游", "mihoyo", "莉莉丝", "叠纸", "完美世界",
    "三七互娱", "昆仑万维", "猎豹移动", "搜狐", "新浪", "凤凰网", "优酷", "爱奇艺",
    "商汤", "sensetime", "旷视", "megvii", "依图", "yitu", "云从", "cloudwalk",
    "科大讯飞", "iflytek", "大疆", "dji", "影石", "insta360", "石头科技", "roborock",
    "科沃斯", "ecovacs", "追觅", "dreame", "云鲸", "narwal", "中芯国际", "smic",
    "华虹", "寒武纪", "cambricon", "地平线", "horizon robotics", "黑芝麻", "壁仞",
    "沐曦", "燧原", "天数智芯", "摩尔线程", "兆芯", "龙芯", "飞腾", "海光", "浪潮",
    "inspur", "联想", "lenovo", "中兴", "zte", "烽火", "紫光", "长江存储", "长鑫存储",
    "京东方", "boe", "tcl", "海信", "hisense", "创维", "格力", "gree", "美的", "midea",
    "海尔", "haier", "安克创新", "anker", "蔚来", "nio", "小鹏", "xpeng", "理想汽车",
    "li auto", "比亚迪", "byd", "吉利", "geely", "长城汽车", "奇瑞", "长安汽车",
    "上汽", "一汽", "东风汽车", "广汽", "北汽", "零跑", "哪吒汽车", "极氪", "岚图",
    "阿维塔", "赛力斯", "宁德时代", "catl", "亿纬锂能", "国轩高科", "中创新航",
    "欣旺达", "天齐锂业", "赣锋锂业", "华友钴业", "洛阳钼业", "紫金矿业", "中国铝业",
    "五矿", "宝武", "鞍钢", "河钢", "沙钢", "平安", "中国平安", "陆金所", "微众银行",
    "众安", "招商银行", "工商银行", "建设银行", "中国银行", "农业银行", "万科",
    "碧桂园", "恒大", "龙湖", "华润", "万达", "中国移动", "中国电信", "中国联通",
    "国家电网", "南方电网", "中国石油", "中国石化", "中国商飞", "中国中车",
}


def is_material(item: dict) -> bool:
    """Keep the ledger focused on material tech/growth deals.

    IPOs stay because a filing/pricing/debut is a discrete event even when the
    amount is undisclosed. For M&A and other exits, require $10M+, a tech
    sector, startup relevance, or a structurally notable exit type.
    """
    if item.get("section") == "ipo":
        return True
    value = (item.get("value") or {})
    usd = value.get("usd_est") if value.get("disclosed") else None
    if usd and usd >= 10_000_000:
        return True
    if item.get("startup_focus"):
        return True
    if item.get("sector") in TECH_SECTORS:
        return True
    if item.get("section") == "other" and item.get("subtype") in {
        "pe-buyout", "mbo", "spac-merger", "reverse-merger",
    }:
        return True
    return False


def section_of(title: str, snippet: str = "") -> str:
    t = title or ""
    s = snippet or ""
    if re.search(r"(独立上市|分拆上市|spin-?off ipo|carve-?out ipo)", t, re.I):
        return "ipo"
    if re.search(r"\bspac\b", t, re.I):
        return "other"
    m_ma = re.match(r"^.{2,55}?\s+(acquires?|to acquire|buys?|merges? with)\b", t, re.I)
    if m_ma and "ipo" not in t[:m_ma.start()].lower() and not re.search(
        r"(files? for ipo|prices? ipo|goes public|debuts?|ipo filing|ipo pricing)", t, re.I
    ):
        return "ma"
    if re.search(r"\b(acquisition|acquires?|buyout|merger)\b", t, re.I) and not re.search(
        r"(files? for ipo|prices? ipo|goes public|debuts?|ipo filing|ipo pricing|filed|priced)", t, re.I
    ):
        return "ma"
    ma_title = re.search(r"(acquires?|acquisition of|to acquire|merger|buyout|takeover|item 2\.01|收购|并购|合并|私有化)", t, re.I)
    ipo_title = re.search(r"(?<!post-)\bipo\b|files? for ipo|prices? ipo|go(?:es)? public|public listing|debuts?|ipo filing|递表|招股|定价|挂牌|上市首日|过会", t, re.I)
    if ma_title and not ipo_title:
        return "ma"
    if ipo_title and not ma_title:
        return "ipo"
    ma = 3 * (len(MA_RE.findall(t)) + len(MA_ZH.findall(t))) + len(MA_RE.findall(s)) + len(MA_ZH.findall(s))
    ipo = 3 * (len(IPO_RE.findall(t)) + len(IPO_ZH.findall(t))) + len(IPO_RE.findall(s)) + len(IPO_ZH.findall(s))
    other = 3 * (len(OTHER_RE.findall(t)) + len(OTHER_ZH.findall(t))) + len(OTHER_RE.findall(s)) + len(OTHER_ZH.findall(s))
    if other >= max(ma, ipo) and other > 0:
        return "other"
    if ipo > ma:
        return "ipo"
    return "ma"


def subtype_of(text: str, section: str) -> str:
    t = text.lower()
    if re.search(r"(shut ?down|shuts down|winds down|关停|停止运营)", t):
        return "shutdown"
    if re.search(r"(liquidat|清算|解散)", t):
        return "liquidation"
    if re.search(r"(bankrupt|restructur|破产重整|债务重组)", t):
        return "restructuring"
    if re.search(r"(acqui-?hire|talent acquisition|收购团队|人才收购)", t):
        return "acqui-hire"
    if re.search(r"(management buyout|\bmbo\b|管理层收购)", t):
        return "mbo"
    if re.search(r"(private equity|\bpe\b|sponsor|leveraged buyout|\blbo\b|私募股权|财务收购)", t):
        return "pe-buyout"
    if re.search(r"(secondary sale|secondary offering|老股转让|sell.?down|secondary share)", t):
        return "secondary-sale"
    if re.search(r"(tender offer|要约收购)", t):
        return "tender-offer"
    if re.search(r"(\bspac\b|special purpose acquisition|特殊目的收购公司)", t):
        return "spac-merger"
    if re.search(r"(reverse merger|借壳)", t):
        return "reverse-merger"
    if re.search(r"(direct listing|直接上市)", t):
        return "direct-listing"
    if section == "ipo":
        if re.search(r"(withdraw|calls off|撤回|终止发行)", t):
            return "ipo-withdrawn"
        if re.search(r"(debut|first day|begins trading|上市首日|挂牌交易)", t):
            return "ipo-debut"
        if re.search(r"(prices?|priced|定价(?!在即|在望|临近|即将)|发行价)", t):
            return "ipo-priced"
        return "ipo-filing"
    if re.search(r"(carve-?out|divest|剥离|分拆)", t):
        return "carve-out"
    if re.search(r"(asset sale|出售资产)", t):
        return "asset-sale"
    if re.search(r"(merger of equals|对等合并)", t):
        return "merger-of-equals"
    if re.search(r"(stake|入股|股权收购|strategic investment)", t):
        return "stake-acquisition"
    return "strategic-acquisition" if section == "ma" else "other"


def status_of(text: str, section: str) -> str:
    t = text.lower()
    if re.search(r"(withdraw|calls off|撤回|终止发行)", t):
        return "withdrawn"
    if re.search(r"(terminat|abandon|calls off|终止|取消)", t):
        return "terminated"
    if re.search(r"(complet|closes?|closed|完成|交割)", t):
        return "completed"
    if re.search(r"(prices?|priced|定价(?!在即|在望|临近|即将))", t):
        return "priced"
    if re.search(r"(debut|begins trading|上市首日|挂牌)", t):
        return "debuted"
    if re.search(r"(files?|filed|递交|申请|递表)", t):
        return "filed"
    if re.search(r"(regulatory approval|antitrust|cfius|samr|待监管|反垄断)", t):
        return "pending-regulatory"
    if re.search(r"(reportedly|sources say|据报|知情人士)", t):
        return "reported"
    if re.search(r"(rumou?r|in talks|weighs|传闻|据悉)", t):
        return "rumored"
    if section == "ipo":
        return "announced"
    return "announced"


# ── Region / sector ───────────────────────────────────────────────────────

BAY = [
    "bay area", "silicon valley", "san francisco", "sf", "palo alto", "menlo park",
    "mountain view", "sunnyvale", "santa clara", "san jose", "cupertino",
    "redwood city", "oakland", "berkeley", "fremont", "san mateo", "foster city",
    "los gatos", "santa cruz", "旧金山", "湾区", "硅谷", "帕洛阿尔托", "山景城",
]
CHINA = [
    "china", "chinese", "beijing", "shanghai", "shenzhen", "hangzhou", "guangzhou",
    "suzhou", "nanjing", "chengdu", "wuhan", "xi'an", "hefei", "hong kong", "macau",
    "中国", "北京", "上海", "深圳", "杭州", "广州", "苏州", "南京", "成都", "武汉",
    "西安", "合肥", "香港", "澳门", "大中华",
]
EUROPE = [
    "london", "paris", "berlin", "munich", "stockholm", "amsterdam", "zurich",
    "dublin", "madrid", "barcelona", "milan", "copenhagen", "oslo", "helsinki",
    "欧洲", "伦敦", "巴黎", "柏林", "慕尼黑",
]
US_OTHER = [
    "new york", "boston", "seattle", "austin", "los angeles", "chicago", "miami",
    "denver", "atlanta", "dallas", "houston", "washington", "philadelphia",
    "纽约", "波士顿", "西雅图", "奥斯汀", "洛杉矶", "芝加哥",
]

SECTORS = {
    "AI/ML": ["artificial intelligence", " ai ", "machine learning", "llm", "generative ai", "人工智能", "大模型", "机器学习", "aigc"],
    "Fintech": ["fintech", "payments", "banking", "insurance", "lending", "crypto", "金融科技", "支付", "保险", "信贷"],
    "Healthcare": ["health", "biotech", "pharma", "medical", "therapeutics", "diagnostics", "医疗", "生物", "医药", "健康"],
    "Consumer/E-commerce": ["consumer", "e-commerce", "ecommerce", "retail", "marketplace", "consumer goods", "消费", "电商", "零售"],
    "Semiconductors/Hardware": ["semiconductor", "chip", "foundry", "wafer", "hardware", "芯片", "半导体", "晶圆"],
    "Cybersecurity": ["cybersecurity", "security", "infosec", "网络安全", "信息安全"],
    "Climate/Energy": ["climate", "energy", "battery", "solar", "ev", "清洁能源", "新能源", "电池", "光伏"],
    "Mobility/Transport": ["mobility", "transport", "autonomous", "robotaxi", "logistics", "出行", "自动驾驶", "物流"],
    "Media/Gaming": ["media", "gaming", "games", "streaming", "content", "媒体", "游戏", "流媒体"],
    "Robotics/Space": ["robotics", "robot", "space", "satellite", "机器人", "航天", "卫星"],
    "SaaS/Enterprise": ["saas", "enterprise software", "cloud", "software", "企业服务", "云计算", "软件"],
}


def detect_region(text: str, language: str, source: str = "", title: str = "") -> str:
    t = text.lower()
    bay = sum(1 for k in BAY if k in t)
    china = sum(1 for k in CHINA if k in t)
    europe = sum(1 for k in EUROPE if k in t)
    us = sum(1 for k in US_OTHER if k in t)
    if bay and china:
        return "cross_border"
    if bay:
        return "bay_area"
    if china:
        return "china"
    if europe:
        return "europe"
    if us:
        return "us_other"
    if language == "zh":
        domestic = ("36kr", "36氪", "第一财经", "虎嗅", "新浪", "证券之星", "东方财富", "财新", "界面", "钛媒体", "猎云")
        if any(s in source.lower() or s in source for s in domestic):
            # A Chinese-language domestic source covering a Latin-named company
            # is often global news; do not default it to China.
            if re.match(r"^[A-Za-z]", (title or "").strip()):
                return "other"
            return "china"
        return "other"
    if language == "en" and any(s in source for s in ("TechNode", "Pandaily", "SCMP")):
        return "china"
    return "other"


def detect_sector(title: str, snippet: str = "") -> str:
    t = f" {(title or '').lower()} "
    s = f" {(snippet or '').lower()} "
    if re.search(r"(semiconductor|chipmaker|\bchip\b|芯片|半导体|晶圆|gpu)", t, re.I):
        return "Semiconductors/Hardware"
    if re.search(r"(?<![A-Za-z])(ai|artificial intelligence)(?![A-Za-z])|人工智能|大模型", t, re.I):
        return "AI/ML"
    scores = {
        sector: 3 * sum(1 for k in words if k in t) + sum(1 for k in words if k in s)
        for sector, words in SECTORS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Other"


def infer_people_signal(text: str, source_url: str) -> dict[str, Any] | None:
    t = text.lower()
    patterns = [
        ("layoff", r"(layoff|lays off|job cuts|cut jobs|redundanc|裁员|减员)"),
        ("hiring", r"(hiring|plans to hire|adds? \d+ jobs|招聘|扩招)"),
        ("retention", r"(retention package|retention bonus|留任|保留奖金)"),
        ("leadership", r"(ceo|cfo|chro|appoints?|steps? down|resign|任命|辞职|卸任)"),
        ("equity", r"(lockup|lock-up|secondary|tender offer|解禁|老股转让|股权激励)"),
    ]
    for kind, pattern in patterns:
        m = re.search(pattern, t, re.I)
        if m:
            start = max(0, m.start() - 60)
            end = min(len(text), m.end() + 100)
            snippet = re.sub(r"\s+", " ", text[start:end]).strip()
            return {"type": kind, "text": snippet, "source_url": source_url}
    return None


# ── Dedup ─────────────────────────────────────────────────────────────────

def merge_items(group: list[dict]) -> dict:
    group = sorted(group, key=lambda x: (x.get("source_tier", 3), -len(x.get("snippet", ""))))
    primary = dict(group[0])
    provenance = []
    snippets = [x.get("snippet", "") for x in group if x.get("snippet")]
    primary["snippet"] = max(snippets, key=len) if snippets else ""
    sources = []
    for item in group:
        name = item.get("source", "")
        if name and name not in sources:
            sources.append(name)
        provenance.append({
            "name": name,
            "url": item.get("url", ""),
            "tier": item.get("source_tier", 3),
            "published_at": item.get("published_at"),
        })
    primary["provenance"] = provenance
    primary["source_count"] = len(sources)
    primary["sources"] = sources
    primary["startup_focus"] = any(x.get("startup_focus") for x in group)
    primary["paywalled"] = all(x.get("paywalled") for x in group)
    primary["first_seen"] = min((x.get("date") for x in group if x.get("date")), default=primary.get("date"))
    primary["last_seen"] = max((x.get("date") for x in group if x.get("date")), default=primary.get("date"))
    hn = [x.get("hn") or {} for x in group if (x.get("hn") or {}).get("points")]
    if hn:
        primary["hn"] = max(hn, key=lambda h: h.get("points", 0))
    images = [x.get("image_url") for x in group if x.get("image_url")]
    if images:
        primary["image_url"] = images[0]
    return primary


def dedup(items: list[dict]) -> list[dict]:
    by_url: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        by_url[canonical_url(item.get("url", ""))].append(item)
    merged = [merge_items(group) for group in by_url.values()]

    # Title-similarity pass, bucketed to avoid O(n^2) on large periods.
    buckets: dict[str, list[dict]] = defaultdict(list)
    for item in merged:
        norm = normalize_title(item.get("title", ""))
        key = norm[:14] if norm else item.get("url", "")
        buckets[key].append(item)

    result: list[dict] = []
    # Compare only inside the same title bucket. Previously this flattened all
    # buckets and compared every pair (O(n²)), which cost ~17s on 615 items.
    for bucket in buckets.values():
        used: set[int] = set()
        for i, item in enumerate(bucket):
            if i in used:
                continue
            group = [item]
            for j in range(i + 1, len(bucket)):
                if j in used:
                    continue
                other = bucket[j]
                try:
                    gap = abs((date.fromisoformat(item["date"]) - date.fromisoformat(other["date"])).days)
                except Exception:
                    gap = 0
                if gap > 4:
                    continue
                if title_similar(item.get("title", ""), other.get("title", "")) >= 0.86:
                    group.append(other)
                    used.add(j)
            used.add(i)
            result.append(merge_items(group) if len(group) > 1 else item)
    return result


def _company_key(item: dict) -> str:
    name = (item.get("company") or "").lower()
    name = re.sub(r"[\s\-—_/·.,，。:：;；()（）\"'“”]+", "", name)
    name = re.sub(r"(同意|拟|将|宣布|完成|计划|正式|已|以|联合|携手)$", "", name)
    # Normalize common corporate suffixes so "Denglin Tech" and "Denglin
    # Technology" dedup together.
    name = re.sub(r"(technology|technologies|tech|semiconductor|pharmaceuticals?|pharma|therapeutics|holdings?|group|inc|corp|corporation|ltd|llc|co)$", "", name)
    name = re.sub(r"(科技|集团|股份|控股)$", "", name)
    return name[:60]


def merge_deal_group(group: list[dict]) -> dict:
    group = sorted(
        group,
        key=lambda x: (x.get("source_tier", 3), -(x.get("score") or 0), -len(x.get("snippet") or "")),
    )
    primary = dict(group[0])
    provenance = []
    sources = []
    seen_urls = set()
    for item in group:
        for src in item.get("provenance") or []:
            url = src.get("url")
            if url and url not in seen_urls:
                seen_urls.add(url)
                provenance.append(src)
        for name in item.get("sources") or [item.get("source")]:
            if name and name not in sources:
                sources.append(name)
    primary["provenance"] = provenance or primary.get("provenance") or []
    primary["sources"] = sources
    primary["source_count"] = len(sources)
    primary["score"] = max((x.get("score") or 0) for x in group)
    primary["first_seen"] = min((x.get("first_seen") or x.get("published_at") or "") for x in group)
    primary["last_seen"] = max((x.get("last_seen") or x.get("published_at") or "") for x in group)
    hn = [x.get("hn") or {} for x in group if (x.get("hn") or {}).get("points")]
    if hn:
        primary["hn"] = max(hn, key=lambda h: h.get("points", 0))
    images = [x.get("image_url") for x in group if x.get("image_url")]
    if images:
        primary["image_url"] = images[0]
    if not (primary.get("value") or {}).get("disclosed"):
        for item in group:
            if (item.get("value") or {}).get("disclosed"):
                primary["value"] = item["value"]
                break
    if not primary.get("people_signal"):
        for item in group:
            if item.get("people_signal"):
                primary["people_signal"] = item["people_signal"]
                break
    # Do not copy title_zh from a different headline: it can describe a
    # different status (e.g. a withdrawal) than the primary title. The enriching
    # agent translates the primary headline.
    primary["duplicate_candidates"] = sorted({
        c for x in group for c in (x.get("duplicate_candidates") or [])
    })
    primary["labels"] = build_labels(primary)
    return primary


def dedup_deals(items: list[dict]) -> list[dict]:
    """Second-pass dedup after classification, using company + section + date."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for item in items:
        key = _company_key(item)
        if len(key) < 2:
            continue
        groups[(item.get("section", ""), key)].append(item)

    included_ids: set[str] = set()
    out: list[dict] = []
    for (_section, _key), group in groups.items():
        if len(group) == 1:
            continue
        group = sorted(group, key=lambda x: x.get("published_at") or "")
        cluster: list[dict] = []
        for item in group:
            if not cluster:
                cluster = [item]
                continue
            try:
                gap = (date.fromisoformat(item["published_at"][:10]) - date.fromisoformat(cluster[-1]["published_at"][:10])).days
            except Exception:
                gap = 0
            if gap <= 4:
                cluster.append(item)
            else:
                if len(cluster) > 1:
                    merged = merge_deal_group(cluster)
                    included_ids.update(x["id"] for x in cluster)
                    out.append(merged)
                else:
                    included_ids.add(cluster[0]["id"])
                    out.append(cluster[0])
                cluster = [item]
        if len(cluster) > 1:
            merged = merge_deal_group(cluster)
            included_ids.update(x["id"] for x in cluster)
            out.append(merged)
        else:
            included_ids.add(cluster[0]["id"])
            out.append(cluster[0])

    for item in items:
        if item["id"] not in included_ids:
            out.append(item)

    # Value-based pass: the same large deal is often described with different
    # headlines (e.g. two regulators approving the same $15.4B merger). Match on
    # section + disclosed value + close date, then merge.
    value_index: dict[tuple[str, int], int] = {}
    result: list[dict] = []
    for item in out:
        value = (item.get("value") or {})
        usd = value.get("usd_est") if value.get("disclosed") else None
        if usd and usd >= 100_000_000:
            key = (item.get("section", ""), int(round(float(usd) / 1_000_000)))
            idx = value_index.get(key)
            if idx is not None:
                try:
                    gap = abs((date.fromisoformat(item["published_at"][:10]) - date.fromisoformat(result[idx]["published_at"][:10])).days)
                except Exception:
                    gap = 0
                if gap <= 3 and (title_similar(result[idx].get("title", ""), item.get("title", "")) >= 0.55
                                 or shared_token(result[idx].get("title", ""), item.get("title", ""))):
                    result[idx] = merge_deal_group([result[idx], item])
                    continue
        value_index[(item.get("section", ""), int(round(float(usd or 0) / 1_000_000)))] = len(result)
        result.append(item)
    return result


def mark_duplicate_candidates(items: list[dict]) -> None:
    """Flag plausible cross-language duplicates for agent review."""
    zh = [x for x in items if has_cjk(x.get("title", ""))]
    en = [x for x in items if not has_cjk(x.get("title", ""))]
    for z in zh:
        ztext = f"{z.get('title','')} {z.get('snippet','')}".lower()
        for e in en:
            etext = f"{e.get('title','')} {e.get('snippet','')}".lower()
            if z.get("section") != e.get("section"):
                continue
            for alias, domain in ALIASES.items():
                if len(alias) < 3:
                    continue
                if alias in ztext and (alias in etext or domain.split(".")[0].lower() in etext):
                    z.setdefault("duplicate_candidates", []).append(e.get("id"))
                    e.setdefault("duplicate_candidates", []).append(z.get("id"))
                    break


# ── Build items ───────────────────────────────────────────────────────────

def make_deal_item(raw: dict, idx: int) -> dict:
    title = raw.get("title", "")
    snippet = raw.get("snippet", "")
    text = f"{title} {snippet}"
    section = section_of(title, snippet)
    subtype = subtype_of(text, section)
    status = status_of(text, section)
    guess = extract_company_guess(title, section)
    company = guess.get("company") or title[:60]
    value = parse_value(text, purpose="ipo" if section == "ipo" else "deal")
    ipo = build_ipo(text, profile=value) if section == "ipo" else None
    if ipo and ipo.get("amount_raised_usd"):
        value = {
            "amount": ipo["amount_raised_usd"], "currency": "USD",
            "usd_est": ipo["amount_raised_usd"], "disclosed": True, "qualifier": "reported",
        }
    hq = company_hq(company)
    if hq:
        country, region = hq
    else:
        region = detect_region(text, raw.get("language", "en"), raw.get("source", ""), title)
        country = COUNTRY_BY_REGION.get(region, "其他")
        if region == "other":
            if re.search(r"(美国|U\.S\.|United States|\bUS\b)", text, re.I):
                country = "美国"
            elif re.search(r"(英国|UK|United Kingdom)", text, re.I):
                country = "英国"
            elif re.search(r"(日本|Japan)", text, re.I):
                country = "日本"
            elif re.search(r"(韩国|Korea)", text, re.I):
                country = "韩国"
            elif re.search(r"(新加坡|Singapore)", text, re.I):
                country = "新加坡"
        if region == "china" and company and not has_cjk(company):
            ckey = company.lower()
            if ckey in ALIASES and ckey not in CHINA_COMPANY_NAMES:
                region = "other"
                country = "其他"
    sector = detect_sector(title, snippet)
    people = infer_people_signal(text, raw.get("url", "")) if section in {"ma", "other"} else None
    item = {
        "id": hashlib.sha1((raw.get("url", "") + raw.get("title", "")).encode()).hexdigest()[:14],
        "company": company,
        "company_zh": company if has_cjk(company) else "",
        "company_desc_zh": "",
        "title": strip_suffix(raw.get("title", "")),
        "title_zh": raw.get("title", "") if has_cjk(raw.get("title", "")) else "",
        "url": raw.get("url", ""),
        "source": raw.get("source", ""),
        "sources": raw.get("sources") or [raw.get("source", "")],
        "source_tier": raw.get("source_tier", 3),
        "source_count": raw.get("source_count", 1),
        "published_at": raw.get("date"),
        "first_seen": raw.get("first_seen"),
        "last_seen": raw.get("last_seen"),
        "language": raw.get("language", "en"),
        "section": section,
        "subtype": subtype,
        "status": status,
        "confidence": "high" if raw.get("source_tier", 3) == 1 and status in {"completed", "announced", "filed", "priced", "debuted"} else ("medium" if raw.get("source_tier", 3) <= 2 else "low"),
        "country": country,
        "region": region,
        "location": "",
        "sector": sector,
        "acquirer": guess.get("acquirer", ""),
        "target": guess.get("target", ""),
        "investors": [],
        "value": value,
        "ipo": ipo,
        "summary_zh": "",
        "highlights_zh": [],
        "people_signal": people or {},
        "media": {},
        "provenance": raw.get("provenance") or [{"name": raw.get("source", ""), "url": raw.get("url", ""), "tier": raw.get("source_tier", 3), "published_at": raw.get("date")}],
        "hn": raw.get("hn") or {},
        "paywalled": bool(raw.get("paywalled")),
        "startup_focus": bool(raw.get("startup_focus")),
        "duplicate_candidates": raw.get("duplicate_candidates") or [],
        "image_url": raw.get("image_url", ""),
        "score": 0.0,
    }
    if section == "ipo":
        deal_label = f"{company} IPO"
        if ipo and ipo.get("exchange"):
            deal_label += f"（{ipo['exchange']}）"
    elif section == "ma":
        if guess.get("acquirer") and guess.get("acquirer") != company:
            deal_label = f"{guess['acquirer']} 收购 {company}"
        else:
            deal_label = strip_suffix(title)
    else:
        subtype_zh = SUBTYPE_LABELS.get(subtype, ("其他", ""))[0]
        deal_label = f"{company} · {subtype_zh}"
    item["deal_label_zh"] = deal_label
    item["so_what_zh"] = ""
    item["labels"] = build_labels(item)
    validate_labels(item["labels"])
    return item


def build_ipo(text: str, profile: dict[str, Any]) -> dict[str, Any]:
    t = text.lower()
    exchange = ""
    for name in ("nasdaq", "nyse", "hkex", "港交所", "上交所", "深交所", "科创板", "创业板"):
        if name in t:
            exchange = name.upper() if name in {"nasdaq", "nyse", "hkex"} else name
            break
    ticker = ""
    m = re.search(r"\b(?:nasdaq|nyse|hkex|sse|szse)[:\s]+([a-z]{1,5})\b", t)
    if m:
        ticker = m.group(1).upper()
    amount_raised = None
    m = re.search(r"(raise|raising|raised|募资|融资)\D{0,20}(\$?\d[\d,.]*\s*(?:billion|million|bn|mn|b|m|亿|万)?)", text, re.I)
    if m:
        v = parse_value(m.group(0), purpose="ipo")
        if v.get("disclosed"):
            amount_raised = v.get("usd_est")
    valuation = None
    m = re.search(r"(valuation|valued at|估值)\D{0,20}(\$?\d[\d,.]*\s*(?:billion|million|bn|mn|b|m|亿|万)?)", text, re.I)
    if m:
        v = parse_value(m.group(0), purpose="valuation")
        if v.get("disclosed"):
            valuation = v.get("usd_est")
    first_day_pop = None
    m = re.search(r"(first day|首日|debut)\D{0,40}([+-]?\d+(?:\.\d+)?)\s*%", text, re.I)
    if m:
        try:
            first_day_pop = float(m.group(2)) / 100
        except Exception:
            pass
    return {
        "exchange": exchange,
        "ticker": ticker,
        "amount_raised_usd": amount_raised,
        "valuation_usd": valuation,
        "offer_price": None,
        "first_day_pop": first_day_pop,
    }


def score_item(item: dict) -> float:
    value = (item.get("value") or {}).get("usd_est") or 0
    value_score = math.log10(value + 10) * 10 if value else 0
    region_score = {"bay_area": 8, "china": 8, "cross_border": 10, "us_other": 4, "europe": 3, "other": 1}.get(item.get("region"), 0)
    tier_score = {1: 8, 2: 4, 3: 1}.get(item.get("source_tier"), 0)
    startup_score = 4 if item.get("startup_focus") else 0
    hn = item.get("hn") or {}
    hn_score = min(8, math.log10((hn.get("points") or 0) + 1) * 3) if hn else 0
    status_score = {
        "completed": 4, "announced": 3, "priced": 4, "debuted": 4, "filed": 2,
        "reported": 1, "rumored": 0, "withdrawn": -6, "terminated": -6,
    }.get(item.get("status"), 1)
    return round(value_score + region_score + tier_score + startup_score + hn_score + status_score, 2)


# ── Stats ─────────────────────────────────────────────────────────────────

def median(values: list[float]) -> float | None:
    return statistics.median(values) if len(values) >= 5 else None


def compute_stats(items: list[dict], period_type: str, source_health: list[dict], raw_count: int, after_dedup: int) -> dict:
    disclosed = [x for x in items if (x.get("value") or {}).get("disclosed") and (x.get("value") or {}).get("usd_est")]
    values = [float(x["value"]["usd_est"]) for x in disclosed]
    buckets = {"lt_10m": 0, "10m_100m": 0, "100m_1b": 0, "gte_1b": 0, "undisclosed": 0}
    for x in items:
        v = x.get("value") or {}
        if not v.get("disclosed") or not v.get("usd_est"):
            buckets["undisclosed"] += 1
        elif v["usd_est"] >= 1_000_000_000:
            buckets["gte_1b"] += 1
        elif v["usd_est"] >= 100_000_000:
            buckets["100m_1b"] += 1
        elif v["usd_est"] >= 10_000_000:
            buckets["10m_100m"] += 1
        else:
            buckets["lt_10m"] += 1

    ma = [x for x in items if x["section"] == "ma"]
    ipo = [x for x in items if x["section"] == "ipo"]
    other = [x for x in items if x["section"] == "other"]

    def total(rows: list[dict]) -> float:
        return sum(float((x.get("value") or {}).get("usd_est") or 0) for x in rows)

    def ipo_count(status: str) -> int:
        return sum(1 for x in ipo if x.get("status") == status)

    proceeds = []
    for x in ipo:
        amount = (x.get("ipo") or {}).get("amount_raised_usd")
        if not amount and (x.get("value") or {}).get("disclosed"):
            amount = (x.get("value") or {}).get("usd_est")
        if amount:
            proceeds.append(float(amount))
    pops = [x["ipo"]["first_day_pop"] for x in ipo if (x.get("ipo") or {}).get("first_day_pop") is not None]
    exchanges = Counter((x.get("ipo") or {}).get("exchange") or "未披露" for x in ipo)
    exchange_undisclosed = exchanges.pop("未披露", 0)
    exchange_counts = dict(exchanges.most_common())

    regions = Counter(x.get("region") for x in items)
    sectors = Counter(x.get("sector") for x in items)
    buyers = Counter()
    for x in items:
        if x["section"] == "ma":
            if x.get("subtype") in {"pe-buyout", "mbo"}:
                buyers["pe"] += 1
            elif x.get("subtype") == "spac-merger":
                buyers["spac"] += 1
            elif x.get("subtype") in {"strategic-acquisition", "merger-of-equals", "stake-acquisition", "carve-out"}:
                buyers["strategic"] += 1
            else:
                buyers["other"] += 1

    other_counts = Counter(x.get("subtype") for x in other)
    source_ok = sum(1 for h in source_health if h.get("status") == "ok")
    source_failed = sum(1 for h in source_health if h.get("status") == "failed")

    return {
        "core": {
            "total_deals": len(items),
            "disclosed_value_usd": total(items),
            "disclosed_value_share": round(len(disclosed) / max(1, len(items)), 2),
            "median_deal_usd": median(values),
            "largest_deal": ({"company": max(disclosed, key=lambda x: x["value"]["usd_est"]).get("company"), "value_usd": max(values)} if values else None),
            "deal_size_buckets": buckets,
        },
        "sections": {
            "ma": {
                "count": len(ma), "disclosed_value_usd": total(ma),
                "strategic": buyers["strategic"], "financial": buyers["pe"],
                "cross_border": sum(1 for x in ma if x.get("region") == "cross_border"),
                "mega_deals": sum(1 for x in ma if ((x.get("value") or {}).get("usd_est") or 0) >= 1_000_000_000),
            },
            "ipo": {
                "count": len(ipo),
                "filed": ipo_count("filed"), "priced": ipo_count("priced"),
                "debuted": ipo_count("debuted"), "withdrawn": ipo_count("withdrawn"),
                "proceeds_usd": sum(proceeds), "median_proceeds_usd": median(proceeds),
                "median_first_day_pop": median(pops),
                "exchanges": exchange_counts,
                "exchange_undisclosed": exchange_undisclosed,
            },
            "other": {"count": len(other), **{k: other_counts.get(k, 0) for k in (
                "secondary-sale", "pe-buyout", "mbo", "spac-merger", "asset-sale",
                "acqui-hire", "shutdown", "liquidation", "restructuring", "tender-offer",
                "reverse-merger", "carve-out", "other")}},
        },
        "regions": {k: regions.get(k, 0) for k in ("bay_area", "china", "us_other", "europe", "other", "cross_border")},
        "sectors": dict(sectors.most_common()),
        "buyers": {k: buyers.get(k, 0) for k in ("strategic", "pe", "spac", "other")},
        "data_quality": {
            "sources_ok": source_ok,
            "sources_failed": source_failed,
            "items_with_source": sum(1 for x in items if x.get("url")),
            "items_with_disclosed_value": len(disclosed),
            "items_with_verified_source": sum(1 for x in items if str(x.get("url", "")).startswith("http")),
        },
    }


def trending(items: list[dict]) -> tuple[list[dict], list[dict], list[dict], int]:
    sectors = Counter(x.get("sector") for x in items)
    other_sector_count = sectors.pop("Other", 0)
    sector_values: dict[str, float] = defaultdict(float)
    for x in items:
        sector_values[x.get("sector", "Other")] += float((x.get("value") or {}).get("usd_est") or 0)
    trending_sectors = [
        {"sector": s, "count": c, "value_usd": sector_values[s], "takeaway_zh": ""}
        for s, c in sectors.most_common(5)
    ]

    buyers: dict[str, dict] = {}
    for x in items:
        if x["section"] != "ma":
            continue
        name = x.get("acquirer") or ""
        if not name:
            continue
        b = buyers.setdefault(name, {"name": name, "deals": 0, "sectors": set(), "value_usd": 0.0})
        b["deals"] += 1
        b["sectors"].add(x.get("sector", "Other"))
        b["value_usd"] += float((x.get("value") or {}).get("usd_est") or 0)
    active_buyers = [
        {"name": b["name"], "deals": b["deals"], "sectors": sorted(b["sectors"]), "value_usd": b["value_usd"]}
        for b in buyers.values() if b["deals"] >= 2
    ]
    active_buyers.sort(key=lambda x: (-x["deals"], -x["value_usd"]))

    heat = []
    for x in items:
        hn = x.get("hn") or {}
        score = (hn.get("points") or 0) + 2 * (hn.get("comments") or 0) + 5 * (x.get("source_count") or 1)
        if score > 0:
            heat.append({
                "company": x.get("company"), "score": score,
                "hn_points": hn.get("points") or 0,
                "comments": hn.get("comments") or 0,
                "source_count": x.get("source_count") or 1,
            })
    heat.sort(key=lambda x: -x["score"])
    return trending_sectors, active_buyers[:5], heat[:5], other_sector_count


def cap_for(period_type: str, start: str | None = None, end: str | None = None) -> dict[str, int]:
    if period_type == "custom" and start and end:
        try:
            days = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
            period_type = "week" if days <= 10 else "month" if days <= 45 else "quarter" if days <= 120 else "half"
        except Exception:
            period_type = "month"
    return {
        "week": {"ma": 10, "ipo": 8, "other": 8},
        "month": {"ma": 15, "ipo": 12, "other": 10},
        "quarter": {"ma": 20, "ipo": 15, "other": 12},
        "half": {"ma": 25, "ipo": 18, "other": 15},
        "year": {"ma": 25, "ipo": 18, "other": 15},
    }.get(period_type, {"ma": 15, "ipo": 12, "other": 10})


def ledger_row(item: dict) -> dict:
    value = item.get("value") or {}
    return {
        "id": item["id"],
        "company": item.get("company"),
        "deal": item.get("title"),
        "deal_label": item.get("deal_label_zh") or item.get("title"),
        "disclosed": bool(value.get("disclosed") and value.get("usd_est")),
        "value_usd": value.get("usd_est") or 0,
        "value_text": value_text(value),
        "region": item.get("region"),
        "region_label": item.get("labels", {}).get("region_display"),
        "sector": item.get("sector"),
        "date": item.get("published_at"),
        "source_url": item.get("url"),
        "subtype": item.get("labels", {}).get("subtype"),
        "status": item.get("labels", {}).get("status"),
        "logo_fallback": monogram(item.get("company") or ""),
        "logo_color": color_for(item.get("company") or ""),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Process raw deal news")
    parser.add_argument("raw_json")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--lang", default="zh", choices=["zh", "en"])
    parser.add_argument("--scope", default="tech", choices=["tech", "all"])
    parser.add_argument("--min-value", type=float, default=0)
    parser.add_argument("--include-rumors", action="store_true")
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument("--media-workers", type=int, default=8, help="Parallel media workers")
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    raw_path = Path(args.raw_json)
    raw = json.loads(raw_path.read_text())
    period = raw["period"]
    out_dir = Path(args.out_dir) if args.out_dir else raw_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.perf_counter()
    raw_items = raw.get("items", [])
    print(f"Raw items: {len(raw_items)}", file=sys.stderr)
    t_dedup = time.perf_counter()
    items = dedup(raw_items)
    print(f"After dedup: {len(items)} ({time.perf_counter() - t_dedup:.2f}s)", file=sys.stderr)

    filtered: list[dict] = []
    for raw_item in items:
        title = raw_item.get("title", "")
        snippet = raw_item.get("snippet", "")
        text = f"{title} {snippet}"
        if not text.strip():
            continue
        if is_noise(title, snippet):
            continue
        if args.scope == "tech" and is_non_tech(title, snippet):
            continue
        item = make_deal_item(raw_item, len(filtered))
        item["score"] = score_item(item)
        if item["status"] == "rumored" and not args.include_rumors:
            continue

        # SEC S-1/F-1 filings are high-volume and often non-tech. Keep only
        # filings whose company name signals tech/biotech/health or is a known
        # company; the rest are not useful for a tech/growth exit brief.
        if raw_item.get("raw_source") == "sec_edgar" and item["section"] == "ipo":
            if not (
                TECH_HINT.search(title)
                or TECH_HINT_ZH.search(title)
                or re.search(r"(biotech|pharma|therapeutic|medical|health|dental|bio)", title, re.I)
                or find_known_company(title)
            ):
                continue

        # The section must be supported by the headline, not just the snippet.
        if item["section"] == "ma" and not (MA_RE.search(title) or MA_ZH.search(title)):
            continue
        if item["section"] == "ipo" and not (IPO_RE.search(title) or IPO_ZH.search(title)):
            continue
        if item["section"] == "other" and not (OTHER_RE.search(title) or OTHER_ZH.search(title)):
            continue
        if item["section"] == "ma" and FUND_ZH.search(title) and not re.search(r"(收购|并购|acquire|acquisition)", title, re.I):
            continue
        if item["section"] == "ipo" and IPO_NOISE_ZH.search(title) and not re.search(
            r"(IPO|递表|招股|定价|挂牌|过会|上市首日|开盘|拟上市|申请上市|冲刺上市)", title
        ):
            continue
        if len(title.strip()) < 8:
            continue
        filtered.append(item)

    # Second-pass dedup: same company + section + close dates often appear in
    # multiple outlets with different wording (especially EN/ZH coverage).
    before = len(filtered)
    filtered = dedup_deals(filtered)
    print(f"After company dedup: {before} → {len(filtered)}", file=sys.stderr)
    filtered = [x for x in filtered if is_material(x)]
    print(f"After materiality filter: {len(filtered)}", file=sys.stderr)

    mark_duplicate_candidates(filtered)
    for item in filtered:
        item["score"] = score_item(item)
        item["labels"] = build_labels(item)
        validate_labels(item["labels"])

    caps = cap_for(period["type"], period.get("start"), period.get("end"))
    sections = []
    def sort_key(item: dict) -> tuple:
        value = item.get("value") or {}
        disclosed = bool(value.get("disclosed") and value.get("usd_est"))
        return (
            0 if disclosed else 1,
            -(float(value.get("usd_est") or 0) if disclosed else 0.0),
            -(item.get("score") or 0),
            item.get("published_at") or "",
        )

    for sec_id, sec_label, sec_label_en in (("ma", "并购", "M&A"), ("ipo", "IPO", "IPO"), ("other", "其他退出", "Other Exits")):
        rows = sorted([x for x in filtered if x["section"] == sec_id], key=sort_key)
        main_rows = [x for x in rows if not args.min_value or ((x.get("value") or {}).get("usd_est") or 0) >= args.min_value]
        main_rows = main_rows[: caps[sec_id]]
        main_ids = {x["id"] for x in main_rows}
        ledger_rows = [ledger_row(x) for x in rows if x["id"] not in main_ids]
        disclosed_ledger = [r for r in ledger_rows if r.get("disclosed")]
        undisclosed_ledger = [r for r in ledger_rows if not r.get("disclosed")]
        ledger = disclosed_ledger
        if disclosed_ledger and undisclosed_ledger:
            ledger = disclosed_ledger + [{"separator": True, "label": "未披露金额"}]
        ledger += undisclosed_ledger
        if not rows:
            continue
        sections.append({
            "id": sec_id,
            "label": sec_label,
            "label_en": sec_label_en,
            "count": len(rows),
            "disclosed_value_usd": sum(float((x.get("value") or {}).get("usd_est") or 0) for x in rows),
            "thesis_zh": "",
            "analysis_zh": [],
            "implications_zh": {"vc": [], "founders": [], "hr": []},
            "items": main_rows,
            "ledger": ledger,
        })

    # Media for main cards only. Per-card work is network-heavy (Google News
    # resolution, OG image, logo lookup), so process cards in parallel.
    media_items = [item for section in sections for item in section["items"]]
    t_media = time.perf_counter()
    if not args.no_images:
        with ThreadPoolExecutor(max_workers=max(1, args.media_workers)) as pool:
            futures = {
                pool.submit(build_media, item, out_dir, period["slug"], False, True): item
                for item in media_items
            }
            for future in as_completed(futures):
                item = futures[future]
                try:
                    item["media"] = future.result()
                except Exception as exc:
                    print(f"  media failed for {item.get('company', '')[:40]}: {exc}", file=sys.stderr)
                    item["media"] = build_media(item, out_dir, period["slug"], no_images=True, allow_network=False)
    else:
        for item in media_items:
            item["media"] = build_media(item, out_dir, period["slug"], no_images=True, allow_network=False)
    print(f"  media: {time.perf_counter() - t_media:.1f}s for {len(media_items)} cards", file=sys.stderr)

    stats = compute_stats(filtered, period["type"], raw.get("source_health", []), len(raw_items), len(items))
    ts, active_buyers, heat, other_sector_count = trending(filtered)
    stats["other_sector_count"] = other_sector_count
    talent = []
    for item in filtered:
        ps = item.get("people_signal") or {}
        if ps.get("type"):
            talent.append({
                "company": item.get("company"),
                "signal": ps["type"],
                "text": ps.get("text", ""),
                "source_url": ps.get("source_url", item.get("url", "")),
            })

    pulse = {k: sum(1 for t in talent if t.get("signal") == k) for k in ("hiring", "layoff", "retention", "leadership", "equity")}
    hr_report = {
        "headline_zh": "",
        "pulse": pulse,
        "judgment_zh": [],
        "signals": [
            {
                "company": t.get("company"),
                "signal": t.get("signal"),
                "fact_zh": t.get("text", ""),
                "inference_zh": "",
                "org_thinking_zh": "",
                "action_zh": "",
                "validation_zh": "",
                "confidence": "medium",
                "source_url": t.get("source_url", ""),
            }
            for t in talent[:8]
        ],
        "org_themes_zh": [],
        "action_plan": [],
        "due_diligence_questions": [],
        "metrics": ["关键岗位空缺率", " regretted attrition", "offer acceptance", "关键人才保留率", "薪酬竞争力"],
        "caveat_zh": "分析基于公开信息，需结合公司内部数据验证；不构成法律或薪酬建议。",
    }

    positive_items = [x for x in filtered if x.get("status") not in {"withdrawn", "terminated"}]
    top_items = sorted(positive_items or filtered, key=lambda x: -x["score"])[:5]
    onepager_kpis = [
        {"label": "交易数", "value": str(stats["core"]["total_deals"])},
        {"label": "披露金额", "value": money(stats["core"]["disclosed_value_usd"])},
        {"label": "最大交易", "value": money((stats["core"]["largest_deal"] or {}).get("value_usd"))},
        {"label": "湾区/中国占比", "value": f"{round(100 * (stats['regions']['bay_area'] + stats['regions']['china']) / max(1, stats['core']['total_deals']))}%"},
    ]

    processed = {
        "period": period,
        "generated_at": raw.get("generated_at"),
        "lang": args.lang,
        "coverage": {
            "sources_scanned": len(raw.get("source_health", [])),
            "sources_ok": stats["data_quality"]["sources_ok"],
            "sources_failed": stats["data_quality"]["sources_failed"],
            "raw_items": len(raw_items),
            "after_dedup": len(items),
            "after_filter": len(filtered),
            "main_cards": sum(len(s["items"]) for s in sections),
            "ledger_items": sum(1 for s in sections for r in s["ledger"] if not r.get("separator")),
        },
        "stats": stats,
        "comparison": None,
        "exec_summary_zh": [],
        "market_watch_zh": [],
        "trending_sectors": ts,
        "other_sector_count": other_sector_count,
        "active_buyers": active_buyers,
        "heat_ranking": heat,
        "what_to_watch_zh": [],
        "talent_watch_zh": talent[:8],
        "hr_report": hr_report,
        "deal_of_period": ({"company": top_items[0].get("company"), "title_zh": top_items[0].get("title_zh") or top_items[0].get("title"), "value_usd": (top_items[0].get("value") or {}).get("usd_est"), "region": top_items[0].get("region"), "summary_zh": "", "cover_path": (top_items[0].get("media") or {}).get("cover_path", "")} if top_items else None),
        "onepager": {
            "headline_zh": "",
            "kpis": onepager_kpis,
            "top_deal_ids": [x["id"] for x in top_items],
            "insights_zh": [],
            "caption_zh": "",
            "confirmed_only": True,
        },
        "sections": sections,
        "sources": sorted({(x.get("source") or "") for x in filtered}) ,
        "source_health": raw.get("source_health", []),
        "methodology_zh": "数据来自公开新闻、公司公告、交易所与监管文件；仅统计已披露金额，未披露交易不计入金额汇总。历史区间覆盖为公开来源的最佳努力，不代表穷尽所有交易。",
        "disclaimer_zh": "仅供信息参考，不构成投资建议。",
    }

    # Clean sources to objects
    processed["sources"] = [{"name": s} for s in processed["sources"] if s]

    out_path = Path(os.path.expanduser(args.output))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(processed, ensure_ascii=False, indent=2))
    print(f"Saved {len(filtered)} deals ({sum(len(s['items']) for s in sections)} cards, {sum(len(s['ledger']) for s in sections)} ledger) → {out_path}", file=sys.stderr)
    print(f"Total processing time: {time.perf_counter() - t_start:.1f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
