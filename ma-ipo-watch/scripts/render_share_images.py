#!/usr/bin/env python3
"""Render the four standard share cards and the WeChat Moments one-pager.

Usage:
    python3 render_share_images.py processed.json
    python3 render_share_images.py processed.json --no-onepager
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from PIL import Image

from labels import PEOPLE_SIGNALS, REGION_LABELS, SECTOR_LABELS, SUBTYPE_LABELS
from media import image_data_uri

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

CHROME_CANDIDATES = [
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
    "chrome",
    "msedge",
    "microsoft-edge",
]
MAC_CHROME = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


def find_browser() -> str | None:
    env = os.environ.get("CHROME_BIN") or os.environ.get("CHROMIUM_BIN")
    if env and Path(env).exists():
        return env
    for name in CHROME_CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    for path in MAC_CHROME:
        if Path(path).exists():
            return path
    return None


def money(n: float | None) -> str:
    if n is None:
        return "—"
    if n >= 1_000_000_000:
        return f"${n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"${n / 1_000_000:.0f}M"
    if n >= 1_000:
        return f"${n / 1_000:.0f}K"
    return f"${n:.0f}"


def trunc(text: str, n: int) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def generated_display(value: str | None) -> str:
    if not value:
        return datetime.now().strftime("%Y年%m月%d日")
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%Y年%m月%d日")
    except Exception:
        return value[:10]


def logo_uri(item: dict[str, Any], out_dir: Path) -> str:
    media = item.get("media") or {}
    if media.get("logo_path"):
        return image_data_uri(media["logo_path"], out_dir)
    return ""


def deal_row(item: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    labels = item.get("labels") or {}
    media = item.get("media") or {}
    value = item.get("value") or {}
    date = (item.get("published_at") or "")[:10]
    meta = item.get("deal_label_zh") or " · ".join(x for x in [
        labels.get("subtype") or item.get("subtype") or "",
        labels.get("region_display") or REGION_LABELS.get(item.get("region", ""), ""),
        date,
    ] if x)
    return {
        "company": trunc(item.get("company") or item.get("title_zh") or item.get("title") or "—", 30),
        "meta": trunc(meta, 46),
        "value": money(value.get("usd_est")) if value.get("disclosed") else "未披露",
        "region": labels.get("region_display") or REGION_LABELS.get(item.get("region", ""), ""),
        "logo_uri": logo_uri(item, out_dir),
        "logo_fallback": media.get("logo_fallback") or (item.get("company") or "?")[:1],
        "logo_color": media.get("logo_color") or "#1F4E79",
    }


def section_items(data: dict[str, Any], section_id: str) -> list[dict[str, Any]]:
    for section in data.get("sections") or []:
        if section.get("id") == section_id:
            return section.get("items") or []
    return []


def all_main_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for section in data.get("sections") or []:
        items.extend(section.get("items") or [])
    return sorted(items, key=lambda x: -(x.get("score") or 0))


def all_items_by_value(data: dict[str, Any]) -> list[dict[str, Any]]:
    items = all_main_items(data)
    disclosed = [
        x for x in items
        if (x.get("value") or {}).get("disclosed") and (x.get("value") or {}).get("usd_est")
    ]
    disclosed.sort(key=lambda x: -float((x.get("value") or {}).get("usd_est") or 0))
    undisclosed = [x for x in items if x not in disclosed]
    undisclosed.sort(key=lambda x: -(x.get("score") or 0))
    return disclosed + undisclosed


def section_insights(data: dict[str, Any], section_id: str, fallback: list[str]) -> list[str]:
    for section in data.get("sections") or []:
        if section.get("id") == section_id:
            out = []
            for bullet in section.get("analysis_zh") or []:
                text = bullet.get("text", "") if isinstance(bullet, dict) else str(bullet)
                if text:
                    out.append(text)
            if out:
                return [trunc(x, 64) for x in out[:2]]
    return [trunc(x, 64) for x in fallback[:2]]


def summary_card(data: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    stats = data.get("stats") or {}
    core = stats.get("core") or {}
    sec = stats.get("sections") or {}
    regions = stats.get("regions") or {}
    total = max(1, core.get("total_deals", 0))
    kpis = [
        {"label": "交易数", "value": str(core.get("total_deals", 0))},
        {"label": "披露金额", "value": money(core.get("disclosed_value_usd"))},
        {"label": "并购", "value": str((sec.get("ma") or {}).get("count", 0))},
        {"label": "IPO 申报/定价", "value": f"{(sec.get('ipo') or {}).get('filed', 0)} / {(sec.get('ipo') or {}).get('priced', 0)}"},
        {"label": "其他退出", "value": str((sec.get("other") or {}).get("count", 0))},
        {"label": "湾区+中国", "value": f"{round(100 * (regions.get('bay_area', 0) + regions.get('china', 0)) / total)}%"},
    ]
    insights = data.get("exec_summary_zh") or []
    if not insights:
        insights = [x.get("theme", "") for x in (data.get("market_watch_zh") or []) if x.get("theme")]
    if not insights:
        insights = [f"本期收录 {core.get('total_deals', 0)} 笔交易，披露金额 {money(core.get('disclosed_value_usd'))}。"]
    headline = (data.get("onepager") or {}).get("headline_zh") or (insights[0] if insights else "本期并购与IPO市场概览")
    return {
        "accent": "#1F4E79",
        "kicker": "并购与IPO观察 · 本期总结",
        "period": data.get("period", {}).get("label", ""),
        "title": trunc(headline, 56),
        "sub": "全球并购、IPO 与其他退出方式 · 湾区/中国重点",
        "kpis": kpis,
        "list_title": "本期精选交易",
        "list_sub": "按披露金额排序",
        "deals": [deal_row(x, out_dir) for x in all_items_by_value(data)[:5]],
        "insights": [trunc(x, 58) for x in insights[1:4]],
        "watch": [trunc(x, 50) for x in (data.get("what_to_watch_zh") or [])[:2]],
        "footer_left": "数据来源：公开新闻、公司公告、交易所与监管文件；仅统计已披露金额。仅供信息参考，不构成投资建议。",
        "generated": generated_display(data.get("generated_at")),
    }


def section_card(data: dict[str, Any], section_id: str, out_dir: Path) -> dict[str, Any]:
    label_map = {"ma": ("并购 M&A", "#1F4E79"), "ipo": ("IPO", "#1E7A5A"), "other": ("其他退出", "#9A5B13")}
    label, accent = label_map[section_id]
    items = section_items(data, section_id)
    items = sorted(
        items,
        key=lambda x: (
            0 if (x.get("value") or {}).get("disclosed") and (x.get("value") or {}).get("usd_est") else 1,
            -float((x.get("value") or {}).get("usd_est") or 0),
            -(x.get("score") or 0),
        ),
    )
    stats = data.get("stats") or {}
    sec = (stats.get("sections") or {}).get(section_id) or {}
    if section_id == "ma":
        kpis = [
            {"label": "交易数", "value": str(sec.get("count", 0))},
            {"label": "披露金额", "value": money(sec.get("disclosed_value_usd"))},
            {"label": "跨境 / 十亿美元级", "value": f"{sec.get('cross_border', 0)} / {sec.get('mega_deals', 0)}"},
        ]
        mini = [
            {"label": "战略买方", "value": str(sec.get("strategic", 0))},
            {"label": "财务买方", "value": str(sec.get("financial", 0))},
            {"label": "跨境", "value": str(sec.get("cross_border", 0))},
        ]
    elif section_id == "ipo":
        kpis = [
            {"label": "申报 / 定价", "value": f"{sec.get('filed', 0)} / {sec.get('priced', 0)}"},
            {"label": "募资总额", "value": money(sec.get("proceeds_usd"))},
            {"label": "撤回", "value": str(sec.get("withdrawn", 0))},
        ]
        mini = [
            {"label": "申报", "value": str(sec.get("filed", 0))},
            {"label": "定价", "value": str(sec.get("priced", 0))},
            {"label": "撤回", "value": str(sec.get("withdrawn", 0))},
        ]
    else:
        kpis = [
            {"label": "交易数", "value": str(sec.get("count", 0))},
            {"label": "PE / SPAC", "value": f"{sec.get('pe-buyout', 0)} / {sec.get('spac-merger', 0)}"},
            {"label": "关停 / 清算", "value": f"{sec.get('shutdown', 0)} / {sec.get('liquidation', 0)}"},
        ]
        mini = [
            {"label": "PE 收购", "value": str(sec.get("pe-buyout", 0))},
            {"label": "SPAC", "value": str(sec.get("spac-merger", 0))},
            {"label": "关停/清算", "value": str((sec.get("shutdown", 0) or 0) + (sec.get("liquidation", 0) or 0))},
        ]
    insights = section_insights(data, section_id, data.get("exec_summary_zh") or [])
    section_watch = next(
        (s.get("watch_zh") for s in (data.get("sections") or []) if s.get("id") == section_id),
        None,
    )
    watch = section_watch or data.get("what_to_watch_zh") or []
    title = f"{label}：本期重点交易"
    if items:
        first = items[0]
        title = first.get("title_zh") or first.get("title") or title
    return {
        "accent": accent,
        "kicker": f"并购与IPO观察 · {label}",
        "period": data.get("period", {}).get("label", ""),
        "title": trunc(title, 56),
        "sub": f"本期 {sec.get('count', 0)} 笔 · 金额仅统计已披露",
        "kpis": kpis,
        "list_title": f"{label} Top 5",
        "list_sub": "按披露金额排序",
        "deals": [deal_row(x, out_dir) for x in items[:5]],
        "mini": mini,
        "insights": insights,
        "watch": [trunc(x, 50) for x in watch[:2]],
        "footer_left": "数据来源：公开新闻、公司公告、交易所与监管文件。仅供信息参考，不构成投资建议。",
        "generated": generated_display(data.get("generated_at")),
    }


def onepager_card(data: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    stats = data.get("stats") or {}
    core = stats.get("core") or {}
    regions = stats.get("regions") or {}
    one = data.get("onepager") or {}
    total = max(1, core.get("total_deals", 0))
    kpis = one.get("kpis") or [
        {"label": "交易数", "value": str(core.get("total_deals", 0))},
        {"label": "披露金额", "value": money(core.get("disclosed_value_usd"))},
        {"label": "最大交易", "value": money((core.get("largest_deal") or {}).get("value_usd"))},
        {"label": "湾区+中国", "value": f"{round(100 * (regions.get('bay_area', 0) + regions.get('china', 0)) / total)}%"},
    ]
    ideas = data.get("exec_summary_zh") or [x.get("theme", "") for x in (data.get("market_watch_zh") or [])]
    headline = one.get("headline_zh") or (ideas[0] if ideas else f"本期并购与IPO市场：{core.get('total_deals', 0)} 笔交易")
    why = one.get("why_zh") or (ideas[0] if ideas else "本期全球并购、IPO 与其他退出市场概览。")
    judgments = one.get("judgments_zh") or [
        f"{x.get('theme', '')}：{x.get('evidence_zh', '')}" for x in (data.get("market_watch_zh") or [])
    ]
    if not judgments:
        judgments = [f"披露金额 {money(core.get('disclosed_value_usd'))}，仅统计已披露交易。"]

    items = all_main_items(data)
    disclosed = [
        x for x in items
        if (x.get("value") or {}).get("disclosed") and (x.get("value") or {}).get("usd_est")
    ]
    disclosed.sort(key=lambda x: -float((x.get("value") or {}).get("usd_est") or 0))
    undisclosed = [x for x in items if x not in disclosed]
    undisclosed.sort(key=lambda x: -(x.get("score") or 0))
    deals = disclosed + undisclosed
    if one.get("top_deal_ids"):
        wanted = set(one["top_deal_ids"])
        deals = [x for x in deals if x.get("id") in wanted]
        deals.sort(key=lambda x: -float((x.get("value") or {}).get("usd_est") or 0))

    sec = stats.get("sections") or {}
    structure = [
        {"label": "并购", "value": str((sec.get("ma") or {}).get("count", 0))},
        {"label": "IPO", "value": str((sec.get("ipo") or {}).get("count", 0))},
        {"label": "其他退出", "value": str((sec.get("other") or {}).get("count", 0))},
        {"label": "披露率", "value": f"{round(100 * (core.get('disclosed_value_share') or 0))}%"},
    ]
    sectors = [
        f"{SECTOR_LABELS.get(x.get('sector', ''), x.get('sector', '其他'))} {x.get('count', 0)}"
        for x in (data.get("trending_sectors") or [])[:3]
    ]

    return {
        "accent": "#1F4E79",
        "period": (data.get("period") or {}).get("label", ""),
        "headline": trunc(headline, 32),
        "sub": "本期精选 · 仅已确认/已宣布交易",
        "why": trunc(why, 72),
        "kpis": kpis[:4],
        "deals": [deal_row(x, out_dir) for x in deals[:5]],
        "judgments": [trunc(x, 58) for x in judgments[:3]],
        "structure": structure,
        "sectors": sectors,
        "watch": [trunc(x, 40) for x in (data.get("what_to_watch_zh") or [])[:2]],
        "footer_left": "数据来源：公开新闻、公司公告、交易所与监管文件；仅统计已披露金额。仅供信息参考，不构成投资建议。",
        "generated": generated_display(data.get("generated_at")),
    }


def hr_page1_card(data: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    hr = data.get("hr_report") or {}
    pulse = hr.get("pulse") or {}
    signals = []
    for s in (hr.get("signals") or [])[:4]:
        signals.append({
            "company": trunc(s.get("company") or "—", 26),
            "signal": s.get("signal") or "retention",
            "signal_label": PEOPLE_SIGNALS.get(s.get("signal") or "", "人才"),
            "confidence": {"high": "高", "medium": "中", "low": "低"}.get(s.get("confidence") or "", "中"),
            "fact": trunc(s.get("fact_zh") or "", 92),
            "inference": trunc(s.get("inference_zh") or "", 96),
            "action": trunc(s.get("action_zh") or "", 96),
        })
    kpis = [
        {"label": "招聘", "value": str(pulse.get("hiring", 0))},
        {"label": "裁员", "value": str(pulse.get("layoff", 0))},
        {"label": "保留", "value": str(pulse.get("retention", 0))},
        {"label": "领导层", "value": str(pulse.get("leadership", 0))},
        {"label": "股权流动性", "value": str(pulse.get("equity", 0))},
    ]
    return {
        "period": (data.get("period") or {}).get("label", ""),
        "headline": trunc(hr.get("headline_zh") or "本期人才与组织判断", 28),
        "kpis": kpis,
        "judgments": [trunc(x, 100) for x in (hr.get("judgment_zh") or [])[:3]],
        "signals": signals,
        "org_themes": [trunc(x, 56) for x in (hr.get("org_themes_zh") or [])[:3]],
        "action_plan": (hr.get("action_plan") or [])[:3],
        "footer_left": "分析基于公开信息，需结合公司内部数据验证；不构成法律、薪酬或投资建议。",
        "generated": generated_display(data.get("generated_at")),
    }


def hr_page2_card(data: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    hr = data.get("hr_report") or {}
    playbook = hr.get("playbook") or {}
    ma_100_day = playbook.get("ma_100_day") or [
        {"horizon": "Day 1", "text": "统一沟通口径、关键人才名单、决策权与汇报线临时安排。"},
        {"horizon": "30 天", "text": "完成组织诊断、薪酬对标、保留包与重叠岗位评估。"},
        {"horizon": "60 天", "text": "确定目标组织架构、关键岗位任命、文化与经理能力计划。"},
        {"horizon": "90 天", "text": "落地绩效与激励、人才盘点、整合复盘与留任跟踪。"},
    ]
    ipo_readiness = playbook.get("ipo_readiness") or [
        "股权激励、期权池与锁定期沟通",
        "公开公司薪酬委员会与披露机制",
        "关键岗位与高管继任计划",
        "HR 合规、内幕交易与行为准则培训",
        "雇主品牌与投资者叙事中的人才故事",
        "HR 数据、编制与人均效能指标",
    ]
    distress = playbook.get("distress") or [
        "遣散方案与当地劳动法/集体协商合规",
        "再就业与 outplacement 服务",
        "知识转移与客户/项目交接清单",
        "经理沟通培训与雇主品牌预案",
    ]
    due_diligence = hr.get("due_diligence_questions") or [
        "组织架构、汇报线与 spans/layers 是否清晰？",
        "关键人风险、保留计划与股权覆盖如何？",
        "薪酬带宽与股权池是否支持未来 12 个月招聘？",
        "过去 12 个月 regretted attrition 与原因？",
        "未来 12 个月招聘计划与雇主品牌现状？",
    ]
    first_90_days = playbook.get("first_90_days") or [
        "先做 stakeholder map，再谈组织设计。",
        "用数据说话：编制、薪酬、流失率、招聘周期。",
        "赢得第一个 quick win，但不要急着改绩效体系。",
        "把 founder/CEO 当成最重要的内部客户。",
        "建立 HR 仪表盘，每月和业务复盘一次。",
    ]
    metrics = hr.get("metrics") or [
        "关键岗位空缺率", "regretted attrition", "offer acceptance",
        "关键人才保留率", "薪酬竞争力",
    ]
    retention_tiers = playbook.get("retention_tiers") or [
        {"tier": "A 类", "text": "不可替代：12–24 个月保留包，直接向 CEO/Founder 汇报。"},
        {"tier": "B 类", "text": "高潜/关键岗位：股权 refresh、发展计划、跨部门曝光。"},
        {"tier": "C 类", "text": "可替代/过渡：绩效管理、岗位合并、友好分手。"},
    ]
    data_checklist = playbook.get("data_checklist") or [
        "组织架构、编制与 spans/layers", "薪酬带宽、股权池与保留包",
        "流失率与 regretted attrition", "招聘管道与 offer acceptance",
        "敬业度/文化诊断", "HR 系统、合规与数据质量",
    ]
    roles = playbook.get("roles") or [
        {"name": "人才伙伴", "text": "关键岗位、招聘、保留与继任。"},
        {"name": "组织设计师", "text": "架构、汇报线、决策权、绩效与激励。"},
        {"name": "变革推动者", "text": "文化整合、沟通节奏、经理能力。"},
    ]
    return {
        "period": (data.get("period") or {}).get("label", ""),
        "headline": trunc(playbook.get("headline_zh") or "从 HRBP 到 HRD：投后与初创组织手册", 28),
        "ma_100_day": ma_100_day,
        "ipo_readiness": [trunc(x, 46) for x in ipo_readiness[:6]],
        "distress": [trunc(x, 42) for x in distress[:4]],
        "due_diligence": [trunc(x, 46) for x in due_diligence[:5]],
        "first_90_days": [trunc(x, 44) for x in first_90_days[:5]],
        "retention_tiers": retention_tiers[:3],
        "data_checklist": [trunc(x, 40) for x in data_checklist[:6]],
        "roles": roles[:3],
        "metrics": metrics[:5],
        "footer_left": "分析基于公开信息，需结合公司内部数据验证；不构成法律、薪酬或投资建议。",
        "generated": generated_display(data.get("generated_at")),
    }


def render_html(template_name: str, css_name: str, card: dict[str, Any], out_html: Path) -> None:
    env = Environment(loader=FileSystemLoader(str(ASSETS)), autoescape=select_autoescape(["html", "xml"]))
    template = env.get_template(template_name)
    html = template.render(css=(ASSETS / css_name).read_text(), card=card)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html)


def screenshot(browser: str, html_path: Path, png_path: Path, width: int = 1080, height: int = 1350) -> bool:
    png_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if png_path.exists():
            png_path.unlink()
    except Exception:
        pass
    cmd = [
        browser,
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        f"--window-size={width},{height}",
        "--virtual-time-budget=800",
        f"--screenshot={png_path}",
        html_path.resolve().as_uri(),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if not png_path.exists() or png_path.stat().st_size < 1000:
            print(f"  screenshot failed: {proc.stderr[-500:]}", file=sys.stderr)
            return False
        with Image.open(png_path) as img:
            if img.size != (width, height):
                img = img.resize((width, height), Image.LANCZOS)
                img.save(png_path, "PNG", optimize=True)
        return True
    except Exception as exc:
        print(f"  screenshot error: {exc}", file=sys.stderr)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Render share cards")
    parser.add_argument("processed_json")
    parser.add_argument("--no-onepager", action="store_true")
    parser.add_argument("--no-standard", action="store_true")
    parser.add_argument("--no-hr", action="store_true")
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    path = Path(os.path.expanduser(args.processed_json))
    data = json.loads(path.read_text())
    out_dir = Path(os.path.expanduser(args.out_dir)) if args.out_dir else path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = (data.get("period") or {}).get("slug") or path.stem.replace("-processed", "")

    browser = find_browser()
    if not browser:
        print("No Chrome/Chromium found; skipping share PNGs. Use Print → Save as PDF in the HTML.", file=sys.stderr)
        return 1
    print(f"Using browser: {browser}", file=sys.stderr)

    # Snap Chromium is confined and cannot read /tmp or hidden cache dirs
    # outside the output tree. Keep the temp HTML beside the output so
    # file:// URLs work on the default ~/Desktop/ma-ipo-watch path.
    temp_root = out_dir / ".cache" / "share"
    temp_root.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix="ma-ipo-watch-share-", dir=temp_root))
    jobs: list[tuple[str, str, str, dict[str, Any]]] = []
    if not args.no_standard:
        jobs.append(("summary", "share-card.html", "share.css", summary_card(data, out_dir)))
        jobs.append(("ma", "share-card.html", "share.css", section_card(data, "ma", out_dir)))
        jobs.append(("ipo", "share-card.html", "share.css", section_card(data, "ipo", out_dir)))
        jobs.append(("other", "share-card.html", "share.css", section_card(data, "other", out_dir)))
    if not args.no_onepager:
        jobs.append(("onepager", "onepager.html", "onepager.css", onepager_card(data, out_dir)))
    if not args.no_hr and (data.get("hr_report") or {}).get("signals"):
        jobs.append(("hr-1", "hr-page1.html", "hr.css", hr_page1_card(data, out_dir)))
        jobs.append(("hr-2", "hr-page2.html", "hr.css", hr_page2_card(data, out_dir)))

    t_render = time.perf_counter()
    made = 0

    def render_job(job: tuple[str, str, str, dict[str, Any]]) -> tuple[str, bool]:
        key, template_name, css_name, card = job
        html_path = temp_dir / f"{slug}-{key}.html"
        png_path = out_dir / f"{slug}-{key}.png"
        render_html(template_name, css_name, card, html_path)
        return key, screenshot(browser, html_path, png_path)

    with ThreadPoolExecutor(max_workers=min(5, max(1, len(jobs)))) as pool:
        futures = [pool.submit(render_job, job) for job in jobs]
        for future in as_completed(futures):
            key, ok = future.result()
            if ok:
                made += 1
                print(f"  {slug}-{key}.png", file=sys.stderr)
    print(f"  render time: {time.perf_counter() - t_render:.1f}s", file=sys.stderr)

    # Caption for the Moments one-pager.
    if not args.no_onepager:
        one = data.get("onepager") or {}
        caption = (one.get("caption_zh") or "").strip()
        if not caption:
            core = (data.get("stats") or {}).get("core") or {}
            ideas = data.get("exec_summary_zh") or []
            headline = one.get("headline_zh") or (ideas[0] if ideas else "本期并购与IPO市场概览")
            caption = (
                f"{data.get('period', {}).get('label', '')}并购与IPO观察：{headline}。"
                f"本期共 {core.get('total_deals', 0)} 笔交易，披露金额 {money(core.get('disclosed_value_usd'))}。"
                "完整版简报另附。#并购 #IPO #VC #创业 #湾区 #中国"
            )
        (out_dir / f"{slug}-onepager-caption.txt").write_text(caption + "\n")

    try:
        shutil.rmtree(temp_dir, ignore_errors=True)
    except Exception:
        pass
    print(f"Rendered {made} images → {out_dir}", file=sys.stderr)
    return 0 if made else 1


if __name__ == "__main__":
    raise SystemExit(main())
