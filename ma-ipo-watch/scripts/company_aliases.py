#!/usr/bin/env python3
"""Company name → domain aliases and small entity-extraction helpers.

The alias map covers common Chinese and cross-border tech companies. English
names fall back to Clearbit Autocomplete when the network is available; unknown
companies get a monogram avatar instead of a guessed domain.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Any

import requests

CACHE_PATH = Path.home() / ".cache" / "ma-ipo-watch" / "company_domains.json"

ALIASES: dict[str, str] = {
    # ── China internet / platforms ──────────────────────────────────────
    "字节跳动": "bytedance.com",
    "字节": "bytedance.com",
    "bytedance": "bytedance.com",
    "抖音": "douyin.com",
    "tiktok": "tiktok.com",
    "阿里巴巴": "alibaba.com",
    "阿里": "alibaba.com",
    "alibaba": "alibaba.com",
    "淘宝": "taobao.com",
    "天猫": "tmall.com",
    "蚂蚁集团": "antgroup.com",
    "蚂蚁": "antgroup.com",
    "ant group": "antgroup.com",
    "支付宝": "alipay.com",
    "腾讯": "tencent.com",
    "tencent": "tencent.com",
    "微信": "wechat.com",
    "wechat": "wechat.com",
    "京东": "jd.com",
    "jd.com": "jd.com",
    "京东物流": "jdlogistics.com",
    "拼多多": "pinduoduo.com",
    "pinduoduo": "pinduoduo.com",
    "temu": "temu.com",
    "美团": "meituan.com",
    "meituan": "meituan.com",
    "大众点评": "dianping.com",
    "小米": "mi.com",
    "xiaomi": "mi.com",
    "华为": "huawei.com",
    "huawei": "huawei.com",
    "荣耀": "honor.com",
    "honor": "honor.com",
    "百度": "baidu.com",
    "baidu": "baidu.com",
    "滴滴": "didiglobal.com",
    "滴滴出行": "didiglobal.com",
    "didi": "didiglobal.com",
    "网易": "netease.com",
    "netease": "netease.com",
    "哔哩哔哩": "bilibili.com",
    "b站": "bilibili.com",
    "bilibili": "bilibili.com",
    "快手": "kuaishou.com",
    "kuaishou": "kuaishou.com",
    "微博": "weibo.com",
    "weibo": "weibo.com",
    "知乎": "zhihu.com",
    "zhihu": "zhihu.com",
    "小红书": "xiaohongshu.com",
    "xiaohongshu": "xiaohongshu.com",
    "得物": "dewu.com",
    "dewu": "dewu.com",
    "shein": "shein.com",
    "希音": "shein.com",
    "菜鸟": "cainiao.com",
    "cainiao": "cainiao.com",
    "顺丰": "sf-express.com",
    "sf express": "sf-express.com",
    "中通": "zto.com",
    "圆通": "yto.net.cn",
    "申通": "sto.cn",
    "韵达": "yundaex.com",
    "极兔": "jtexpress.com",
    "j&t express": "jtexpress.com",
    "携程": "ctrip.com",
    "ctrip": "ctrip.com",
    "去哪儿": "qunar.com",
    "qunar": "qunar.com",
    "唯品会": "vip.com",
    "vip.com": "vip.com",
    "苏宁": "suning.com",
    "国美": "gome.com.cn",
    "米哈游": "mihoyo.com",
    "miHoYo": "mihoyo.com",
    "莉莉丝": "lilith.com",
    "叠纸": "papergames.cn",
    "完美世界": "wanmei.com",
    "三七互娱": "37.com",
    "昆仑万维": "kunlun.com",
    "猎豹移动": "cmcm.com",
    "搜狐": "sohu.com",
    "新浪": "sina.com.cn",
    "凤凰网": "ifeng.com",
    "优酷": "youku.com",
    "爱奇艺": "iqiyi.com",
    "芒果tv": "mgtv.com",
    # ── China AI / chips / hardware ────────────────────────────────────
    "商汤": "sensetime.com",
    "商汤科技": "sensetime.com",
    "sensetime": "sensetime.com",
    "旷视": "megvii.com",
    "旷视科技": "megvii.com",
    "megvii": "megvii.com",
    "依图": "yitu.com",
    "依图科技": "yitu.com",
    "yitu": "yitu.com",
    "云从": "cloudwalk.com",
    "云从科技": "cloudwalk.com",
    "cloudwalk": "cloudwalk.com",
    "科大讯飞": "iflytek.com",
    "iflytek": "iflytek.com",
    "云知声": "unisound.com",
    "思必驰": "aispeech.com",
    "大疆": "dji.com",
    "dji": "dji.com",
    "影石": "insta360.com",
    "insta360": "insta360.com",
    "石头科技": "roborock.com",
    "roborock": "roborock.com",
    "科沃斯": "ecovacs.com",
    "ecovacs": "ecovacs.com",
    "追觅": "dreame.com",
    "dreame": "dreame.com",
    "云鲸": "narwal.com",
    "narwal": "narwal.com",
    "中芯国际": "smic.com",
    "smic": "smic.com",
    "华虹半导体": "hhgrace.com",
    "华虹": "hhgrace.com",
    "寒武纪": "cambricon.com",
    "cambricon": "cambricon.com",
    "地平线": "horizon.ai",
    "horizon robotics": "horizon.ai",
    "黑芝麻智能": "blacksesame.com.cn",
    "黑芝麻": "blacksesame.com.cn",
    "壁仞科技": "birentech.com",
    "壁仞": "birentech.com",
    "沐曦": "metax-tech.com",
    "燧原科技": "enflame-tech.com",
    "天数智芯": "iluvatar.com",
    "摩尔线程": "mthreads.com",
    "兆芯": "zhaoxin.com",
    "龙芯": "loongson.cn",
    "飞腾": "phytium.com.cn",
    "海光": "hygon.cn",
    "海光信息": "hygon.cn",
    "浪潮": "inspur.com",
    "inspur": "inspur.com",
    "联想": "lenovo.com",
    "lenovo": "lenovo.com",
    "中兴": "zte.com.cn",
    "zte": "zte.com.cn",
    "烽火通信": "fiberhome.com",
    "紫光": "unis.com",
    "长江存储": "ymttc.com",
    "长鑫存储": "cxmt.com",
    "华润微": "crmicro.com",
    "士兰微": "silan.com.cn",
    "三安光电": "sanan.com",
    "京东方": "boe.com",
    "boe": "boe.com",
    "tcl": "tcl.com",
    "海信": "hisense.com",
    "创维": "skyworth.com",
    "格力": "gree.com",
    "美的": "midea.com",
    "海尔": "haier.com",
    "九阳": "joyoung.com",
    "苏泊尔": "supor.com",
    "老板电器": "robam.com",
    "方太": "fotile.com",
    "安克创新": "anker.com",
    "anker": "anker.com",
    # ── China auto / mobility / energy ─────────────────────────────────
    "蔚来": "nio.com",
    "nio": "nio.com",
    "小鹏": "xiaopeng.com",
    "小鹏汽车": "xiaopeng.com",
    "xpeng": "xiaopeng.com",
    "理想汽车": "lixiang.com",
    "理想": "lixiang.com",
    "li auto": "lixiang.com",
    "比亚迪": "byd.com",
    "byd": "byd.com",
    "吉利": "geely.com",
    "geely": "geely.com",
    "长城汽车": "gwm.com.cn",
    "奇瑞": "chery.cn",
    "长安汽车": "changan.com.cn",
    "上汽": "saicmotor.com",
    "一汽": "faw.com.cn",
    "东风汽车": "dfmc.com.cn",
    "广汽": "gac.com.cn",
    "北汽": "baic.com.cn",
    "零跑": "leapmotor.com",
    "哪吒汽车": "hozonauto.com",
    "极氪": "zeekrlife.com",
    "岚图": "voyah.com.cn",
    "阿维塔": "avatr.com",
    "赛力斯": "seres.cn",
    "江淮汽车": "jac.com.cn",
    "宁德时代": "catl.com",
    "catl": "catl.com",
    "亿纬锂能": "evebattery.com",
    "国轩高科": "gotion.com",
    "中创新航": "calb-tech.com",
    "欣旺达": "sunwoda.com",
    "天齐锂业": "tianqilithium.com",
    "赣锋锂业": "ganfenglithium.com",
    "华友钴业": "huayou.com",
    "洛阳钼业": "cmoc.com",
    "紫金矿业": "zijinmining.com",
    "中国铝业": "chinalco.com.cn",
    "五矿": "minmetals.com.cn",
    "宝武": "baowugroup.com",
    "鞍钢": "ansteel.cn",
    "河钢": "hbisco.com",
    "沙钢": "shasteel.com.cn",
    # ── China finance / real estate / conglomerates ───────────────────
    "平安": "pingan.com",
    "中国平安": "pingan.com",
    "陆金所": "lufax.com",
    "微众银行": "webank.com",
    "众安保险": "zhongan.com",
    "招商银行": "cmbchina.com",
    "工商银行": "icbc.com.cn",
    "建设银行": "ccb.com",
    "中国银行": "boc.cn",
    "农业银行": "abchina.com",
    "万科": "vanke.com",
    "碧桂园": "countrygarden.com.cn",
    "恒大": "evergrande.com",
    "龙湖": "longfor.com",
    "华润": "crc.com.hk",
    "万达": "wanda.cn",
    "中国移动": "chinamobile.com",
    "中国电信": "chinatelecom.com.cn",
    "中国联通": "chinaunicom.com.hk",
    "国家电网": "sgcc.com.cn",
    "南方电网": "csg.cn",
    "中国石油": "cnpc.com.cn",
    "中国石化": "sinopec.com",
    "中国商飞": "comac.cc",
    "中国中车": "crrcgc.cc",
    # ── US / global tech (for favicon fallback without Clearbit) ───────
    "openai": "openai.com",
    "anthropic": "anthropic.com",
    "oura": "ouraring.com",
    "counsel health": "counselhealth.com",
    "marvell": "marvell.com",
    "lumentum": "lumentum.com",
    "google": "google.com",
    "alphabet": "abc.xyz",
    "microsoft": "microsoft.com",
    "apple": "apple.com",
    "meta": "meta.com",
    "facebook": "meta.com",
    "amazon": "amazon.com",
    "aws": "aws.amazon.com",
    "nvidia": "nvidia.com",
    "intel": "intel.com",
    "amd": "amd.com",
    "qualcomm": "qualcomm.com",
    "broadcom": "broadcom.com",
    "tsmc": "tsmc.com",
    "samsung": "samsung.com",
    "sony": "sony.com",
    "tesla": "tesla.com",
    "spacex": "spacex.com",
    "stripe": "stripe.com",
    "paypal": "paypal.com",
    "square": "squareup.com",
    "block": "block.xyz",
    "coinbase": "coinbase.com",
    "uber": "uber.com",
    "lyft": "lyft.com",
    "airbnb": "airbnb.com",
    "doordash": "doordash.com",
    "instacart": "instacart.com",
    "snowflake": "snowflake.com",
    "databricks": "databricks.com",
    "palantir": "palantir.com",
    "salesforce": "salesforce.com",
    "oracle": "oracle.com",
    "sap": "sap.com",
    "adobe": "adobe.com",
    "zoom": "zoom.us",
    "slack": "slack.com",
    "shopify": "shopify.com",
    "spotify": "spotify.com",
    "netflix": "netflix.com",
    "disney": "disney.com",
    "warner bros": "wbd.com",
    "comcast": "comcast.com",
    "verizon": "verizon.com",
    "at&t": "att.com",
    "t-mobile": "t-mobile.com",
    "pfizer": "pfizer.com",
    "moderna": "modernatx.com",
    "johnson & johnson": "jnj.com",
    "merck": "merck.com",
    "abbvie": "abbvie.com",
    "amgen": "amgen.com",
    "gilead": "gilead.com",
    "novartis": "novartis.com",
    "roche": "roche.com",
    "astrazeneca": "astrazeneca.com",
    "glaxosmithkline": "gsk.com",
    "bayer": "bayer.com",
    "siemens": "siemens.com",
    "bosch": "bosch.com",
    "honeywell": "honeywell.com",
    "ge": "ge.com",
    "3m": "3m.com",
    "ibm": "ibm.com",
    "dell": "dell.com",
    "hp": "hp.com",
    "cisco": "cisco.com",
    "vmware": "vmware.com",
    "servicenow": "servicenow.com",
    "workday": "workday.com",
    "twilio": "twilio.com",
    "okta": "okta.com",
    "crowdstrike": "crowdstrike.com",
    "palo alto networks": "paloaltonetworks.com",
    "fortinet": "fortinet.com",
    "zscaler": "zscaler.com",
    "cloudflare": "cloudflare.com",
    "mongodb": "mongodb.com",
    "elastic": "elastic.co",
    "confluent": "confluent.io",
    "hashicorp": "hashicorp.com",
    "gitlab": "gitlab.com",
    "github": "github.com",
    "atlassian": "atlassian.com",
    "figma": "figma.com",
    "canva": "canva.com",
    "notion": "notion.so",
    "airtable": "airtable.com",
    "asana": "asana.com",
    "monday.com": "monday.com",
    "calendly": "calendly.com",
    "rippling": "rippling.com",
    "gusto": "gusto.com",
    "deel": "deel.com",
    "remote": "remote.com",
    "brex": "brex.com",
    "ramp": "ramp.com",
    "plaid": "plaid.com",
    "chime": "chime.com",
    "robinhood": "robinhood.com",
    "affirm": "affirm.com",
    "klarna": "klarna.com",
    "revolut": "revolut.com",
    "wise": "wise.com",
    "adyen": "adyen.com",
    "checkout.com": "checkout.com",
    "nubank": "nubank.com.br",
    "grab": "grab.com",
    "gojek": "gojek.com",
    "sea": "sea.com",
    "shopee": "shopee.com",
    "lazada": "lazada.com",
    "rakuten": "rakuten.com",
    "mercado libre": "mercadolibre.com",
    "flipkart": "flipkart.com",
    "zomato": "zomato.com",
    "swiggy": "swiggy.com",
    "ola": "olacabs.com",
    "paytm": "paytm.com",
    "phonepe": "phonepe.com",
    "razorpay": "razorpay.com",
    "cred": "cred.club",
    "meesho": "meesho.com",
    "byju's": "byjus.com",
    "unacademy": "unacademy.com",
    "vedantu": "vedantu.com",
    "dream11": "dream11.com",
    "zerodha": "zerodha.com",
}

# Company headquarters for the companies most likely to appear in a weekly
# brief. Keeping this explicit is more reliable than guessing from a Chinese
# headline (e.g. Anthropic is 美国 · 湾区, not 其他).
COMPANY_HQ: dict[str, tuple[str, str]] = {
    "anthropic": ("美国", "bay_area"),
    "openai": ("美国", "bay_area"),
    "hugging face": ("美国", "us_other"),
    "vanta": ("美国", "bay_area"),
    "nscale": ("英国", "europe"),
    "oura": ("芬兰", "europe"),
    "alibaba": ("中国", "china"),
    "阿里巴巴": ("中国", "china"),
    "labcorp": ("美国", "us_other"),
    "big caring": ("马来西亚", "other"),
    "windward": ("瑞士", "europe"),
    "agomab": ("比利时", "europe"),
    "doubleu games": ("韩国", "other"),
    "万代南梦宫": ("日本", "other"),
    "bandai namco": ("日本", "other"),
    "denglin technology": ("中国", "china"),
    "登临科技": ("中国", "china"),
    "xinde semiconductor": ("中国", "china"),
    "芯德半导体": ("中国", "china"),
    "fangda holdings": ("中国", "china"),
    "方达控股": ("中国", "china"),
    "亚玛顿": ("中国", "china"),
    "荣旗科技": ("中国", "china"),
    "德祺顺": ("中国", "china"),
    "深圳锐博": ("中国", "china"),
    "岳西风电": ("中国", "china"),
    "钰泰半导体": ("中国", "china"),
    "泰格医药": ("中国", "china"),
    "2家光伏子公司": ("中国", "china"),
    "korai flix": ("美国", "other"),
    "nemi": ("美国", "other"),
}

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def company_hq(name: str) -> tuple[str, str] | None:
    """Return (country, region_key) for a known company, best-effort."""
    key = _norm(name)
    if not key:
        return None
    if key in COMPANY_HQ:
        return COMPANY_HQ[key]
    for alias, hq in COMPANY_HQ.items():
        if len(alias) >= 4 and (alias in key or key in alias):
            return hq
    return None


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


_CACHE_LOCK = threading.Lock()


def _load_cache() -> dict[str, str]:
    with _CACHE_LOCK:
        try:
            return json.loads(CACHE_PATH.read_text())
        except Exception:
            return {}


def _save_cache(cache: dict[str, str]) -> None:
    with _CACHE_LOCK:
        try:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2))
        except Exception:
            pass


def lookup_domain(name: str, allow_network: bool = True) -> str | None:
    """Resolve a company name to a domain, best-effort."""
    name = (name or "").strip()
    if not name:
        return None
    norm = _norm(name)
    if norm in ALIASES:
        return ALIASES[norm]

    # fuzzy alias match for Chinese names embedded in longer strings
    for alias, domain in ALIASES.items():
        if len(alias) >= 3 and (alias in norm or (len(norm) >= 3 and norm in alias)):
            return domain

    cache = _load_cache()
    if name in cache:
        return cache[name] or None

    if not allow_network:
        return None

    # Clearbit Autocomplete is free and works for Latin-script company names.
    # Only accept an exact match or a conservative suffix (e.g. "Oura Health"),
    # otherwise ambiguous names like "Windward" resolve to unrelated companies.
    if re.search(r"[A-Za-z]", name):
        try:
            resp = requests.get(
                "https://autocomplete.clearbit.com/v1/companies/suggest",
                params={"query": name},
                headers={"User-Agent": "ma-ipo-watch/1.0"},
                timeout=8,
            )
            if resp.ok:
                data = resp.json()
                q = name.lower().strip()
                allowed_suffixes = {
                    "inc", "health", "healthcare", "technologies", "technology", "tech",
                    "labs", "laboratories", "group", "therapeutics", "pharma", "bio",
                    "ai", "systems", "software", "networks", "capital", "partners",
                    "holdings", "ventures", "games", "media", "energy",
                }
                for entry in data[:5]:
                    rname = (entry.get("name") or "").lower().strip()
                    ok = rname == q
                    if not ok and rname.startswith(q + " "):
                        suffix = rname[len(q) + 1:].split()[0]
                        ok = suffix in allowed_suffixes
                    if ok and entry.get("domain"):
                        domain = entry["domain"]
                        cache[name] = domain
                        _save_cache(cache)
                        return domain
        except Exception:
            pass
    cache[name] = ""
    _save_cache(cache)
    return None


def monogram(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return "?"
    first = name[0]
    if re.match(r"[A-Za-z]", first):
        return first.upper()
    return first


def color_for(name: str) -> str:
    palette = [
        "#1F4E79", "#1E7A5A", "#9A5B13", "#6B3FA0", "#A33B3B",
        "#2F6F8F", "#4A6B2A", "#7A4E2D", "#3E5C76", "#8A5A44",
    ]
    digest = hashlib.sha256((name or "").encode("utf-8")).hexdigest()
    return palette[int(digest[:8], 16) % len(palette)]


def slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", _norm(name)).strip("-")
    return slug or "company"


_EN_MA_RE = re.compile(
    r"^(?P<a>.{2,80}?)\s+(?:agrees? to acquire|plans? to acquire|announces? (?:the )?acquisition of|"
    r"completes? (?:the )?acquisition of|acquires?|acquired|to acquire|buys?|to buy|bought|"
    r"merges? with|merger with|combines? with|takes? (?:a )?stake in|invests? in)\s+"
    r"(?P<b>.{2,100})$",
    re.I,
)
_EN_PASSIVE_RE = re.compile(
    r"^(?P<a>.{2,80}?)\s+(?:is acquired by|was acquired by|is bought by|"
    r"was bought by|is merging with|to be acquired by)\s+(?P<b>.{2,100})$",
    re.I,
)
_EN_IPO_RE = re.compile(
    r"^(?P<a>.{2,80}?)\s+(?:files? for (?:an )?ipo|prices? (?:its )?ipo|"
    r"goes public|debuts?|lists?|to list|plans? (?:an )?ipo|seeks? (?:an )?ipo|"
    r"withdraws? (?:its )?ipo)\b",
    re.I,
)
_ZH_DEAL_VERBS = (
    "收购", "并购", "合并", "入股", "投资", "增持", "控股", "私有化", "要约收购",
    "受让", "认购", "竞购", "摘牌", "清算", "关停", "停产", "出售",
)
_ZH_PASSIVE_RE = re.compile(
    r"^(?P<a>.{2,50}?)(?:被|获)(?P<b>.{2,40}?)(?:收购|并购|投资|入股|控股)"
)
_CLEAN_PREFIX = re.compile(r"^(?:据报|据悉|消息称|独家|重磅|最新|突发)[:：\s]*")
_CLEAN_SUFFIX = re.compile(
    r"(?:同意|拟|将|宣布|完成|计划|正式|已|以|联合|携手|与|及|和|就|关于|"
    r"[\d,.]+\s*(?:亿|万)?\s*(?:美元|元|人民币|港元)?|[:：，,。.\s-])+$"
)


_SUFFIX_AMOUNT = re.compile(
    r"\s+(?:for|at|in|of|with|to)\s+(?:up to\s*)?\$?[\d,.]+\s*"
    r"(?:billion|million|bn|mn|b|m|亿|万)?\s*(?:deal|acquisition|takeover|merger|bid|valuation)?$",
    re.I,
)


def _clean_company(text: str) -> str:
    text = (text or "").strip()
    text = _CLEAN_PREFIX.sub("", text)
    text = _CLEAN_SUFFIX.sub("", text)
    text = re.split(r"\s+for\s+\$?[\d,.]", text, maxsplit=1)[0]
    text = _SUFFIX_AMOUNT.sub("", text)
    text = re.sub(r"[\d,.]+\s*%", "", text)
    text = re.split(r"股权|股份|取得控制权|控股权|全部股权|多数股权", text)[0]
    text = re.sub(r"\s+(Hong Kong|HK|Shanghai|Beijing|Shenzhen|New York|London|Singapore|Tokyo|Seoul|Mumbai|Bangalore)$", "", text, flags=re.I)
    text = re.sub(r"-[A-Z]$", "", text)
    text = text.strip("，,。.:：;；-— “”\"'（）()[]【】 ")
    text = re.sub(r"\s+", " ", text)
    return text[:60]


_PREFIX_DESCRIPTOR = re.compile(
    r"^(?:(?:Chinese|US|U\.S\.|American|European|Israeli|Indian|Korean|Japanese|"
    r"Southeast Asian|Australian|UK|British|German|French)\s+)?"
    r"(?:(?:AI|GPU|chip|chipmaker|fintech|biotech|healthtech|SaaS|robotics|autonomous|EV|"
    r"cloud|quantum|semiconductor)\s+)?"
    r"(?:maker|company|startup|firm|cloud|giant|developer|provider|group)?\s*",
    re.I,
)
_BACKED_PREFIX = re.compile(r"^[A-Za-z0-9&.\-]+-backed\s+", re.I)


_EXPLICIT_PREFIXES = (
    "Chinese GPU maker ", "Chinese chipmaker ", "Chinese AI startup ", "Chinese AI company ",
    "Chinese ", "US ", "U.S. ", "American ", "European ", "Israeli ", "Indian ", "Korean ",
    "Japanese ", "Australian ", "UK ", "British ", "German ", "French ",
    "Chipmaker ", "GPU maker ", "AI cloud ", "AI startup ", "AI company ", "AI giant ",
    "Physical-AI maker ", "Physical AI maker ",
    "Fintech startup ", "Fintech company ", "Biotech company ", "Biotech startup ",
    "Healthtech startup ", "SaaS startup ", "Robotics startup ", "Autonomous driving startup ",
)
_ENTITY_VERB = re.compile(
    r"\s+(Expands|Seeks|Raises|Plans|Files|Prices|Mulls|Clears|Wins|Launches|Announces|"
    r"Acquires|Buys|Agrees|Completes|Earns|Reports|Reveals|Confirms|Denies|Weighs|"
    r"Nets|Secures|Closes|Starts|Begins|Draws|Pulls|"
    r"To|Is|Are|Was|Were|Has|Have|Will|May|Could)\b"
)


def _capitalized_entity(title: str) -> str:
    text = re.sub(r"[’']s\b", "", title or "")
    text = _BACKED_PREFIX.sub("", text)
    for prefix in _EXPLICIT_PREFIXES:
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):]
            break
    text = _PREFIX_DESCRIPTOR.sub("", text)
    m = re.match(r"^([A-Z][A-Za-z0-9&.'\-]*(?:\s+[A-Z][A-Za-z0-9&.'\-]*){0,3})", text)
    if m:
        candidate = m.group(1).strip()
        candidate = _ENTITY_VERB.split(candidate)[0].strip()
        candidate = re.sub(r"\s+(Inc|Corp|Corporation|Ltd|LLC|Co)$", "", candidate)
        if len(candidate) >= 2:
            return candidate
    return ""


_DEAL_KEYWORD_RE = re.compile(
    r"(收购|并购|合并|入股|投资|增持|控股|私有化|上市|IPO|招股|定价|递表|挂牌|"
    r"acquire|acquisition|merger|buyout|takeover|ipo|goes public|files for|"
    r"debut|public listing|prices|pricing|raises|roadshow)",
    re.I,
)
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def find_known_company(title: str) -> str | None:
    """Return the known company alias closest to a deal keyword in the title.

    The returned value preserves the title's original casing (e.g. "Anthropic"),
    which is what the card should display.
    """
    original = title or ""
    text = original.lower()
    positions = [m.start() for m in _DEAL_KEYWORD_RE.finditer(text)]
    if not positions:
        return None
    best: tuple[int, str] | None = None
    for alias in ALIASES:
        if len(alias) < 3:
            continue
        if re.search(r"[a-z]", alias):
            if len(alias) < 4:
                continue
            m = re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text)
            if not m:
                continue
            idx = m.start()
            matched = original[idx: idx + len(alias)]
        else:
            idx = original.find(alias)
            if idx < 0:
                continue
            matched = alias
        after = text[idx + len(alias): idx + len(alias) + 12]
        if re.match(r"[-’']?s?\s*[- ]?backed", after):
            continue  # investor adjective, not the subject company
        dist = min(abs(idx - p) for p in positions)
        if best is None or dist < best[0]:
            best = (dist, matched)
    return best[1] if best else None


def extract_company_guess(title: str, section: str = "ma") -> dict[str, str]:
    """Heuristically extract company / acquirer / target from a headline."""
    title = re.sub(r"\s+[-|]\s+[^-|]{2,40}$", "", title or "").strip()
    result = {"company": "", "acquirer": "", "target": ""}
    known = find_known_company(title)
    cap = _clean_company(_capitalized_entity(title))
    preferred = known or (cap if re.match(r"^[A-Za-z]", title) and len(cap) >= 3 else "")

    def finalize(res: dict[str, str]) -> dict[str, str]:
        if preferred:
            res["company"] = preferred
            if not res.get("target"):
                res["target"] = preferred
        return res

    if section in {"ma", "other"}:
        m = _EN_PASSIVE_RE.match(title)
        if m:
            company, acquirer = _clean_company(m.group("a")), _clean_company(m.group("b"))
            result.update(company=company, target=company, acquirer=acquirer)
            return finalize(result)
        m = _EN_MA_RE.match(title)
        if m:
            acquirer, company = _clean_company(m.group("a")), _clean_company(m.group("b"))
            result.update(company=company, target=company, acquirer=acquirer)
            return finalize(result)
        m = _ZH_PASSIVE_RE.match(title)
        if m:
            company, acquirer = _clean_company(m.group("a")), _clean_company(m.group("b"))
            result.update(company=company, target=company, acquirer=acquirer)
            return finalize(result)
        # Chinese active deal: split at the earliest deal verb, not the first
        # verb in the list (e.g. 私有化 before 控股 in "私有化方达控股").
        hits = [(title.find(v), v) for v in _ZH_DEAL_VERBS if title.find(v) >= 2]
        if hits:
            idx, verb = min(hits, key=lambda x: x[0])
            acquirer = _clean_company(title[:idx])
            target = _clean_company(title[idx + len(verb):])
            target = re.split(r"[，,。；;]", target)[0].strip()
            if re.search(r"[\u4e00-\u9fff]", target) and " " in target:
                first = target.split()[0]
                if 2 <= len(first) <= 16:
                    target = first
            if len(target) > 30:
                target = target[:30]
            if acquirer and target:
                if verb in {"清算", "关停", "停产", "出售"}:
                    # The subject is the company exiting/closing, not the asset.
                    result.update(company=acquirer, target=acquirer, acquirer=acquirer)
                else:
                    result.update(company=target, target=target, acquirer=acquirer)
                return finalize(result)
    else:
        m = _EN_IPO_RE.match(title)
        if m:
            company = _clean_company(m.group("a"))
            result.update(company=company, target=company)
            return finalize(result)
        if _CJK_RE.search(title):
            m = re.match(r"^(?P<a>.{2,80}?)(?:申请|拟|计划|正式)?(?:上市|IPO|挂牌|递表|招股|定价)", title)
            if m:
                company = _clean_company(m.group("a"))
                result.update(company=company, target=company)
                return finalize(result)

    # fallback: first meaningful capitalized entity, then first phrase
    fallback = _capitalized_entity(title)
    if not fallback:
        fallback = re.split(r"[，,。:：;；|]", title, maxsplit=1)[0]
        fallback = " ".join(fallback.split()[:4])
    fallback = _clean_company(fallback)
    result.update(company=fallback[:60], target=fallback[:60])
    return finalize(result)


def display_name(item: dict[str, Any]) -> str:
    return (
        item.get("company_zh")
        or item.get("company")
        or item.get("title_zh")
        or item.get("title")
        or "未知公司"
    )
