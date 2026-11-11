#!/usr/bin/env python3
"""Generate the self-contained HTML brief from processed JSON.

Usage:
    python3 generate_html.py processed.json
    python3 generate_html.py --rebuild-dir ~/Desktop/ma-ipo-watch
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from labels import PEOPLE_SIGNALS, REGION_LABELS, SECTOR_LABELS, SUBTYPE_LABELS
from media import image_data_uri, png_data_uri

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

KIND_LABELS = {
    "signal": "趋势",
    "driver": "驱动",
    "risk": "风险",
    "watch": "关注",
}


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


def pct(n: float | None) -> str:
    if n is None:
        return "—"
    return f"{n * 100:.0f}%"


def date_display(value: str | None) -> str:
    if not value:
        return "—"
    try:
        if "T" in value:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return f"{dt.month}月{dt.day}日"
        d = datetime.fromisoformat(value[:10])
        return f"{d.month}月{d.day}日"
    except Exception:
        return value[:10]


def generated_display(value: str | None) -> str:
    if not value:
        return datetime.now().strftime("%Y年%m月%d日 %H:%M")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.strftime("%Y年%m月%d日 %H:%M")
    except Exception:
        return value


def unique_sources(item: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for src in item.get("provenance") or []:
        url = src.get("url") or ""
        name = src.get("name") or "来源"
        if not url or url in seen:
            continue
        seen.add(url)
        out.append({"name": name, "url": url})
    if not out and item.get("url"):
        out.append({"name": item.get("source") or "来源", "url": item["url"]})
    return out


def enrich_item(item: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    media = item.get("media") or {}
    value = item.get("value") or {}
    title_zh = item.get("title_zh") or ""
    title = item.get("title") or ""
    summary = item.get("summary_zh") or item.get("snippet") or ""
    summary = summary.strip()
    if len(summary) > 320:
        summary = summary[:317] + "…"
    labels = dict(item.get("labels") or {})
    region_key = item.get("region") or labels.get("region_key") or "other"
    if not labels.get("region_display"):
        labels["region_display"] = labels.get("region") or REGION_LABELS.get(region_key, "其他")
    sector_key = item.get("sector") or labels.get("sector_key") or "Other"
    status_key = item.get("status") or labels.get("status_en") or "announced"
    search_text = " ".join(str(x) for x in [
        title, title_zh, item.get("company"), item.get("company_zh"),
        summary, region_key, labels.get("region"), sector_key, labels.get("sector"),
        labels.get("subtype"), labels.get("status"), item.get("acquirer"),
        " ".join(labels.get("signal_tags") or []),
    ]).lower()

    return {
        **item,
        "anchor": f"deal-{item.get('id', '')}",
        "title_display": title_zh or title,
        "original_title": title if title_zh and title_zh != title else "",
        "summary_display": summary,
        "value_display": money(value.get("usd_est")) if value.get("disclosed") else "未披露",
        "value_usd": value.get("usd_est") or 0,
        "date_display": date_display(item.get("published_at")),
        "region": region_key,
        "sector": sector_key,
        "status": status_key,
        "labels": labels,
        "cover_uri": image_data_uri(media.get("cover_path", ""), out_dir) if media.get("cover_path") else "",
        "logo_uri": image_data_uri(media.get("logo_path", ""), out_dir) if media.get("logo_path") else "",
        "logo_fallback": media.get("logo_fallback") or (item.get("company") or "?")[:1],
        "logo_color": media.get("logo_color") or "#1F4E79",
        "cover_credit": media.get("cover_credit") or "",
        "source_links": unique_sources(item),
        "search_text": search_text,
        "score": item.get("score") or 0,
    }


def build_stats_view(stats: dict[str, Any], sections: list[dict[str, Any]], trending_sectors: list[dict[str, Any]]) -> dict[str, Any]:
    core = stats.get("core") or {}
    buckets = core.get("deal_size_buckets") or {}
    bucket_defs = [
        ("<$10M", "lt_10m"),
        ("$10M–$100M", "10m_100m"),
        ("$100M–$1B", "100m_1b"),
        ("≥$1B", "gte_1b"),
        ("未披露", "undisclosed"),
    ]
    max_bucket = max([buckets.get(k, 0) for _, k in bucket_defs] + [1])
    bucket_rows = [{"label": label, "count": buckets.get(key, 0), "pct": round(100 * buckets.get(key, 0) / max_bucket)} for label, key in bucket_defs]

    regions = stats.get("regions") or {}
    region_defs = [("湾区", "bay_area"), ("中国", "china"), ("美国 · 其他", "us_other"), ("欧洲", "europe"), ("跨境", "cross_border")]
    max_region = max([regions.get(k, 0) for _, k in region_defs] + [1])
    region_rows = [{"label": label, "count": regions.get(key, 0), "pct": round(100 * regions.get(key, 0) / max_region)} for label, key in region_defs]
    other_region_count = regions.get("other", 0)

    sectors = stats.get("sectors") or {}
    sectors = {k: v for k, v in sectors.items() if k != "Other"}
    top_sectors = " · ".join(f"{SECTOR_LABELS.get(k, k)} {v}" for k, v in list(sectors.items())[:3]) or "—"
    other_sector_count = stats.get("other_sector_count") or 0

    ipo = (stats.get("sections") or {}).get("ipo") or {}
    other = (stats.get("sections") or {}).get("other") or {}
    other_defs = [
        ("老股转让", "secondary-sale"), ("PE 收购", "pe-buyout"), ("管理层收购", "mbo"),
        ("SPAC", "spac-merger"), ("资产出售", "asset-sale"), ("人才收购", "acqui-hire"),
        ("关停", "shutdown"), ("清算", "liquidation"), ("破产重整", "restructuring"),
        ("要约收购", "tender-offer"), ("借壳/反向合并", "reverse-merger"), ("分拆", "carve-out"),
    ]
    other_rows = [{"label": label, "count": other.get(key, 0)} for label, key in other_defs if other.get(key, 0)]
    other_rows.sort(key=lambda x: -x["count"])
    if not other_rows:
        other_rows = [{"label": "本期无其他退出", "count": 0}]

    largest = core.get("largest_deal") or {}
    ipo_proceeds = ipo.get("proceeds_usd")
    biggest = [
        {"label": "最大交易", "value": money(largest.get("value_usd")), "detail": largest.get("company") or "—"},
        {"label": "IPO 募资总额", "value": money(ipo_proceeds), "detail": f"{ipo.get('priced', 0)} 家定价"},
        {"label": "最活跃行业", "value": (trending_sectors[0]["sector"] if trending_sectors else "—"), "detail": f"{trending_sectors[0]['count'] if trending_sectors else 0} 笔"},
    ]

    return {
        "buckets": bucket_rows,
        "regions": region_rows,
        "other_region_count": other_region_count,
        "top_sectors": top_sectors,
        "other_sector_count": other_sector_count,
        "ma_value": money((stats.get("sections") or {}).get("ma", {}).get("disclosed_value_usd")),
        "ipo_proceeds": money(ipo_proceeds),
        "ipo_median": money(ipo.get("median_proceeds_usd")),
        "ipo_pop": pct(ipo.get("median_first_day_pop")) if ipo.get("median_first_day_pop") is not None else "—",
        "ipo_exchanges": " · ".join(f"{k} {v}" for k, v in (ipo.get("exchanges") or {}).items()) or "—",
        "ipo_exchange_undisclosed": ipo.get("exchange_undisclosed", 0),
        "other_rows": other_rows,
        "biggest": biggest,
    }


def _leaderboard_row(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "anchor": item["anchor"],
        "company": item.get("company") or item.get("title_display") or "—",
        "deal_label": item.get("deal_label_zh") or item.get("title_display") or "—",
        "subtype": item["labels"].get("subtype", "—"),
        "value_display": item["value_display"],
        "region_label": item["labels"].get("region_display", "—"),
        "date_display": item["date_display"],
        "logo_uri": item.get("logo_uri", ""),
        "logo_fallback": item.get("logo_fallback", "?"),
        "logo_color": item.get("logo_color", "#1F4E79"),
    }


def build_leaderboards(sections: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    items: list[dict[str, Any]] = []
    for section in sections:
        items.extend(section.get("items") or [])
    disclosed = [
        x for x in items
        if (x.get("value") or {}).get("disclosed") and (x.get("value") or {}).get("usd_est")
    ]
    disclosed.sort(key=lambda x: -float((x.get("value") or {}).get("usd_est") or 0))
    undisclosed = [x for x in items if x not in disclosed]
    undisclosed.sort(key=lambda x: -(x.get("score") or 0))
    return [_leaderboard_row(x) for x in disclosed[:10]], [_leaderboard_row(x) for x in undisclosed[:5]]


def render_one(processed_path: Path, out_dir: Path | None = None, no_share: bool = False) -> Path:
    data = json.loads(processed_path.read_text())
    out_dir = out_dir or processed_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    period = data.get("period") or {}
    slug = period.get("slug") or processed_path.stem.replace("-processed", "")

    # Sections: enrich items, normalize analysis/implications, ledger labels.
    sections: list[dict[str, Any]] = []
    for section in data.get("sections") or []:
        items = [enrich_item(x, out_dir) for x in (section.get("items") or [])]
        analysis = []
        for bullet in section.get("analysis_zh") or []:
            if isinstance(bullet, str):
                analysis.append({"text": bullet, "kind": "signal", "kind_label": "趋势"})
            elif isinstance(bullet, dict):
                b = dict(bullet)
                b["kind_label"] = KIND_LABELS.get(b.get("kind", ""), "判断")
                analysis.append(b)
        implications = section.get("implications_zh") or {}
        if not isinstance(implications, dict):
            implications = {}
        ledger = []
        for row in section.get("ledger") or []:
            row = dict(row)
            row["region_label"] = row.get("region_label") or REGION_LABELS.get(row.get("region", ""), "其他")
            row["logo_fallback"] = row.get("logo_fallback") or (row.get("company") or "?")[:1]
            row["logo_color"] = row.get("logo_color") or "#1F4E79"
            ledger.append(row)
        thesis = section.get("thesis_zh") or (analysis[0]["text"] if analysis else "")
        sections.append({
            **section,
            "thesis_zh": thesis,
            "items": items,
            "analysis_zh": analysis,
            "implications_zh": {
                "vc": implications.get("vc") or [],
                "founders": implications.get("founders") or [],
                "hr": implications.get("hr") or [],
            },
            "ledger": ledger,
            "disclosed_value_display": money(section.get("disclosed_value_usd")),
        })

    # Deal of the period: enrich from matching section item if possible.
    dop = data.get("deal_of_period") or {}
    deal_of_period = None
    if dop:
        match = None
        wanted_id = dop.get("item_id")
        if wanted_id:
            for section in sections:
                for item in section["items"]:
                    if item.get("id") == wanted_id:
                        match = item
                        break
                if match:
                    break
        if not match:
            for section in sections:
                for item in section["items"]:
                    if item.get("company") == dop.get("company"):
                        match = item
                        break
                if match:
                    break
        if match:
            deal_of_period = {
                **match,
                "cover_uri": match.get("cover_uri") or "",
                "summary_display": dop.get("summary_zh") or match.get("summary_display") or "",
                "value_display": match.get("value_display") or money(dop.get("value_usd")),
                "region_label": match["labels"].get("region_display", "—"),
                "subtype": match["labels"].get("subtype", "—"),
            }
        else:
            deal_of_period = {
                "anchor": "deal-of-period",
                "title_display": dop.get("title_zh") or dop.get("company") or "本期焦点交易",
                "summary_display": dop.get("summary_zh") or "",
                "value_display": money(dop.get("value_usd")),
                "region_label": REGION_LABELS.get(dop.get("region", ""), "—"),
                "subtype": "—",
                "cover_uri": "",
                "logo_fallback": (dop.get("company") or "?")[:1],
                "company": dop.get("company") or "—",
            }

    stats = data.get("stats") or {}
    stats_view = build_stats_view(stats, sections, data.get("trending_sectors") or [])
    stats_view["buckets"] = stats_view["buckets"]
    core = stats.get("core") or {}
    stats_view["core"] = {
        "total_deals": core.get("total_deals", 0),
        "disclosed_value_display": money(core.get("disclosed_value_usd")),
        "median_display": money(core.get("median_deal_usd")),
        "disclosed_share_display": pct(core.get("disclosed_value_share")),
        "largest_display": money((core.get("largest_deal") or {}).get("value_usd")),
    }
    # The template reads stats.core.* and stats.data_quality.*; make sure they exist.
    stats.setdefault("core", {})
    stats["core"].update(stats_view["core"])
    stats.setdefault("data_quality", {})
    stats.setdefault("buyers", {})
    stats["buyers"].setdefault("strategic", 0)
    stats["buyers"].setdefault("pe", 0)
    stats["buyers"].setdefault("spac", 0)
    stats["buyers"].setdefault("other", 0)

    # KPI strip.
    regions = stats.get("regions") or {}
    total = max(1, core.get("total_deals", 0))
    bay_china = regions.get("bay_area", 0) + regions.get("china", 0)
    kpis = [
        {"label": "交易总数", "value": str(core.get("total_deals", 0)), "sub": f"{len(sections)} 个板块"},
        {"label": "披露交易额", "value": money(core.get("disclosed_value_usd")), "sub": "仅已披露"},
        {"label": "并购", "value": str((stats.get("sections") or {}).get("ma", {}).get("count", 0)), "sub": "M&A"},
        {"label": "IPO 定价", "value": str((stats.get("sections") or {}).get("ipo", {}).get("priced", 0)), "sub": f"申报 {(stats.get('sections') or {}).get('ipo', {}).get('filed', 0)}"},
        {"label": "其他退出", "value": str((stats.get("sections") or {}).get("other", {}).get("count", 0)), "sub": "Secondary / PE / SPAC"},
        {"label": "湾区+中国占比", "value": f"{round(100 * bay_china / total)}%", "sub": f"{bay_china} 笔"},
    ]

    trending = []
    for row in data.get("trending_sectors") or []:
        row = dict(row)
        row["sector"] = SECTOR_LABELS.get(row.get("sector", ""), row.get("sector", "其他"))
        row["value_display"] = money(row.get("value_usd"))
        trending.append(row)

    talent = []
    for row in data.get("talent_watch_zh") or []:
        row = dict(row)
        row["signal_label"] = PEOPLE_SIGNALS.get(row.get("signal", ""), row.get("signal", ""))
        talent.append(row)

    hr_report = dict(data.get("hr_report") or {})
    hr_signals = []
    confidence_labels = {"high": "高", "medium": "中", "low": "低"}
    for row in hr_report.get("signals") or []:
        row = dict(row)
        row["signal_label"] = PEOPLE_SIGNALS.get(row.get("signal", ""), row.get("signal", ""))
        row["confidence_label"] = confidence_labels.get(row.get("confidence", ""), "中")
        hr_signals.append(row)
    hr_report["signals"] = hr_signals

    # Share images.
    share_images = []
    if not no_share:
        for key, label in (("summary", "本期总结"), ("ma", "并购"), ("ipo", "IPO"), ("other", "其他退出"), ("onepager", "朋友圈一页版"), ("hr-1", "HR 报告 1/2"), ("hr-2", "HR 报告 2/2")):
            p = out_dir / f"{slug}-{key}.png"
            if p.exists():
                share_images.append({
                    "key": key,
                    "label": label,
                    "filename": p.name,
                    "data_uri": png_data_uri(p),
                })

    caption = ""
    cap_path = out_dir / f"{slug}-onepager-caption.txt"
    if cap_path.exists():
        caption = cap_path.read_text().strip()
    if not caption:
        caption = (data.get("onepager") or {}).get("caption_zh") or ""

    leaderboard, leaderboard_undisclosed = build_leaderboards(sections)
    env = Environment(
        loader=FileSystemLoader(str(ASSETS)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("template.html")
    html = template.render(
        lang=data.get("lang", "zh"),
        draft=data.get("draft", False),
        period=period,
        generated_at_display=generated_display(data.get("generated_at")),
        coverage=data.get("coverage") or {},
        kpis=kpis,
        deal_of_period=deal_of_period,
        exec_summary_zh=data.get("exec_summary_zh") or [],
        leaderboard=leaderboard,
        leaderboard_undisclosed=leaderboard_undisclosed,
        stats=stats,
        stats_view=stats_view,
        comparison=data.get("comparison"),
        market_watch_zh=data.get("market_watch_zh") or [],
        trending_sectors=trending,
        active_buyers=data.get("active_buyers") or [],
        heat_ranking=data.get("heat_ranking") or [],
        sections=sections,
        talent_watch_zh=talent,
        hr_report=hr_report,
        what_to_watch_zh=data.get("what_to_watch_zh") or [],
        sources=data.get("sources") or [],
        source_health=data.get("source_health") or [],
        methodology_zh=data.get("methodology_zh") or "",
        disclaimer_zh=data.get("disclaimer_zh") or "",
        share_images=share_images,
        caption=caption,
        data_json=json.dumps(data, ensure_ascii=False).replace("</", "<\\/"),
        styles_css=(ASSETS / "styles.css").read_text(),
        app_js=(ASSETS / "app.js").read_text(),
    )
    out_path = out_dir / f"{slug}.html"
    out_path.write_text(html)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate the HTML exit brief")
    parser.add_argument("processed_json", nargs="?", help="Processed JSON file")
    parser.add_argument("--rebuild-dir", help="Regenerate every *-processed.json in a directory")
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--no-share-images", action="store_true")
    args = parser.parse_args()

    if args.rebuild_dir:
        root = Path(os.path.expanduser(args.rebuild_dir))
        files = sorted(root.glob("*-processed.json"))
        if not files:
            print(f"No *-processed.json files in {root}", file=sys.stderr)
            return 1
        for path in files:
            out = render_one(path, Path(os.path.expanduser(args.out_dir)) if args.out_dir else root, args.no_share_images)
            print(f"regenerated {out}", file=sys.stderr)
        return 0

    if not args.processed_json:
        parser.error("processed_json or --rebuild-dir is required")
    path = Path(os.path.expanduser(args.processed_json))
    out_dir = Path(os.path.expanduser(args.out_dir)) if args.out_dir else path.parent
    out = render_one(path, out_dir, args.no_share_images)
    print(f"Generated {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
