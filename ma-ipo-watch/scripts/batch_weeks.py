#!/usr/bin/env python3
"""Batch-generate weekly (or quarterly) M&A/IPO/exit reports.

Folder layout:
    <out-dir>/<iso-year>/W28_20260706_20260712/
    <out-dir>/<iso-year>/Q3_20260701_20260930/

The script only fetches and mechanically processes data. Editorial enrichment
(summaries, deal subtitles, section analysis, HR report) is the agent's job.
Use --draft to create a basic processed JSON, and --render to also generate
HTML/PNG drafts.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fetch_deals import compute_period

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = Path.home() / "Desktop" / "ma-ipo-watch"


def run(cmd: list[str]) -> int:
    print("$ " + " ".join(cmd), file=sys.stderr)
    return subprocess.run(cmd, cwd=SCRIPT_DIR).returncode


def week_dirs(start: date, end: date) -> list[tuple[date, date]]:
    monday = start - timedelta(days=start.weekday())
    weeks = []
    while monday <= end:
        weeks.append((monday, monday + timedelta(days=6)))
        monday += timedelta(days=7)
    return weeks


def quarter_bounds(spec: str) -> tuple[str, date, date, date]:
    """spec: 2026-Q3."""
    try:
        year_s, q_s = spec.split("-Q")
        year, q = int(year_s), int(q_s)
        if q not in (1, 2, 3, 4):
            raise ValueError
    except Exception:
        raise ValueError("quarter must look like 2026-Q3")
    start_month = (q - 1) * 3 + 1
    end_month = start_month + 2
    start = date(year, start_month, 1)
    if end_month == 12:
        end = date(year, 12, 31)
    else:
        end = date(year, end_month + 1, 1) - timedelta(days=1)
    mid = start + timedelta(days=(end - start).days // 2)
    return f"Q{q}", start, end, mid


def folder_for(out_dir: Path, iso_year: int, week: int, start: date, end: date) -> Path:
    return out_dir / str(iso_year) / f"W{week:02d}_{start:%Y%m%d}_{end:%Y%m%d}"


def quarter_folder(out_dir: Path, label: str, start: date, end: date) -> Path:
    return out_dir / str(start.year) / f"{label}_{start:%Y%m%d}_{end:%Y%m%d}"


def raw_semi_paths(folder: Path, period: Any) -> tuple[Path, Path]:
    return folder / f"{period.slug}-raw.json", folder / f"{period.slug}-semi.json"


def draft_enrich(semi_path: Path, processed_path: Path) -> None:
    """Create a basic, clearly draft-quality processed JSON.

    This is intentionally simple. The agent should replace summaries, deal
    labels, section analysis, and the HR report with reviewed content.
    """
    data = json.loads(semi_path.read_text())
    core = (data.get("stats") or {}).get("core") or {}
    coverage = data.get("coverage") or {}
    top = []
    for section in data.get("sections") or []:
        for item in section.get("items") or []:
            if item.get("title_zh"):
                item.setdefault("deal_label_zh", item.get("deal_label_zh") or item.get("title_zh"))
            if not item.get("summary_zh"):
                item["summary_zh"] = item.get("snippet") or item.get("title_zh") or item.get("title") or ""
            if not item.get("highlights_zh"):
                item["highlights_zh"] = []
            top.append(item)
        section.setdefault("thesis_zh", f"{section.get('label','')}共 {section.get('count',0)} 笔交易。")
        section.setdefault("analysis_zh", [])
        section.setdefault("implications_zh", {"vc": [], "founders": [], "hr": []})
        section.setdefault("watch_zh", [])
    if not data.get("exec_summary_zh"):
        data["exec_summary_zh"] = [
            f"本期收录 {core.get('total_deals',0)} 笔交易，披露金额约 {core.get('disclosed_value_usd',0)/1e8:.0f} 亿美元。",
            f"重点交易 {coverage.get('main_cards',0)} 笔，交易清单 {coverage.get('ledger_items',0)} 笔。",
            "草稿：摘要、交易副标题和章节分析待编辑。",
        ]
    if data.get("deal_of_period") and top:
        data["deal_of_period"]["summary_zh"] = top[0].get("summary_zh") or top[0].get("title_zh") or ""
    data.setdefault("onepager", {})
    if not data["onepager"].get("headline_zh"):
        data["onepager"]["headline_zh"] = top[0].get("title_zh") if top else "本期并购与IPO观察"
    if not data["onepager"].get("why_zh"):
        data["onepager"]["why_zh"] = "草稿：本期市场与交易结构待编辑。"
    if not data["onepager"].get("judgments_zh"):
        data["onepager"]["judgments_zh"] = []
    if not data["onepager"].get("kpis"):
        data["onepager"]["kpis"] = [
            {"label": "交易数", "value": str(core.get("total_deals", 0))},
            {"label": "披露金额", "value": f"${(core.get('disclosed_value_usd') or 0)/1e9:.1f}B"},
        ]
    if not data["onepager"].get("top_deal_ids"):
        data["onepager"]["top_deal_ids"] = [x.get("id") for x in top[:5]]
    if not data["onepager"].get("caption_zh"):
        data["onepager"]["caption_zh"] = ""
    if not (data.get("hr_report") or {}).get("signals"):
        data["hr_report"] = {"signals": data.get("talent_watch_zh") or [], "caveat_zh": "草稿，需内部数据验证。"}
    processed_path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    try:
        (processed_path.parent / ".draft").write_text("draft")
    except Exception:
        pass


def render_outputs(processed: Path) -> None:
    run([sys.executable, "render_share_images.py", str(processed)])
    run([sys.executable, "generate_html.py", str(processed)])


def find_html(folder: Path) -> str | None:
    candidates = sorted(folder.glob("*.html"))
    return candidates[0].name if candidates else None


def build_index(out_dir: Path) -> None:
    """Generate a simple year index and a top-level index."""
    years = sorted([p.name for p in out_dir.iterdir() if p.is_dir() and p.name.isdigit()])
    for year in years:
        year_dir = out_dir / year
        entries = []
        for folder in sorted(year_dir.iterdir()):
            if not folder.is_dir() or not (folder.name.startswith("W") or folder.name.startswith("Q")):
                continue
            if folder.name.startswith("W"):
                start_s = end_s = "00000000"
                try:
                    week = int(folder.name[1:3])
                    dates = folder.name.split("_", 1)[1]
                    start_s, end_s = dates.split("_")
                    start = date(int(start_s[:4]), int(start_s[4:6]), int(start_s[6:8]))
                except Exception:
                    week, start = 0, date(1970, 1, 1)
                thursday = start + timedelta(days=3)
                q = (thursday.month - 1) // 3 + 1
                kind = f"W{week:02d}"
                title = f"W{week:02d} · {start_s[:4]}-{start_s[4:6]}-{start_s[6:]} – {end_s[4:6]}-{end_s[6:]}"
            else:
                q = int(folder.name[1]) if len(folder.name) > 1 and folder.name[1].isdigit() else 0
                kind = folder.name.split("_")[0]
                try:
                    qlabel, start_s, end_s = folder.name.split("_")
                    title = f"{qlabel} · {start_s[:4]}-{start_s[4:6]}-{start_s[6:]} – {end_s[4:6]}-{end_s[6:]}"
                except Exception:
                    title = kind
            html = find_html(folder)
            if (folder / ".draft").exists():
                title = "草稿 · " + title
            entries.append({"folder": folder, "kind": kind, "title": title, "q": q, "html": html,
                            "draft": (folder / ".draft").exists()})
        groups: dict[int, list[dict]] = {}
        for entry in entries:
            groups.setdefault(entry["q"], []).append(entry)
        parts = [
            f"<h1>{year} · 并购与IPO观察</h1>",
            "<p class='legend'>精选：已编辑复核，可分享；草稿：机械生成、数值与摘要未复核。</p>",
        ]
        qnames = {1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4"}
        for q in sorted(groups):
            parts.append(f"<h2>{qnames.get(q, '其他')}</h2><div class='grid'>")
            for e in sorted(groups[q], key=lambda x: x["kind"]):
                href = f"{e['folder'].name}/{e['html']}" if e["html"] else ""
                badge = "草稿" if e.get("draft") else "精选"
                if href:
                    parts.append(f"<a class='card' href='{href}'><strong>{e['title']}</strong><span>{e['kind']} · {badge}</span></a>")
                else:
                    parts.append(f"<div class='card pending'><strong>{e['title']}</strong><span>待生成</span></div>")
            parts.append("</div>")
        html = f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{year} · 并购与IPO观察</title>
<style>body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f7f5f0;color:#14181f;max-width:1100px;margin:0 auto;padding:28px}}
h1{{font-size:28px}}h2{{margin-top:28px;font-size:18px;color:#1f4e79}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:10px}}
.card{{display:flex;justify-content:space-between;gap:10px;background:#fffdf9;border:1px solid #ddd8cd;border-radius:12px;padding:12px 14px;text-decoration:none;color:inherit}}
.card:hover{{border-color:#1f4e79}}.card span{{color:#656b76;font-size:12px}}.pending{{opacity:.55}}.legend{{color:#656b76;font-size:13px;margin:-6px 0 18px}}</style></head><body>
{''.join(parts)}</body></html>"""
        (year_dir / "index.html").write_text(html)

    top = "<!doctype html><html lang='zh'><head><meta charset='utf-8'><title>并购与IPO观察</title></head><body><h1>并购与IPO观察</h1><ul>" + "".join(
        f"<li><a href='{y}/index.html'>{y}</a></li>" for y in years
    ) + "</ul></body></html>"
    (out_dir / "index.html").write_text(top)
    print(f"Index: {out_dir / 'index.html'}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch weekly/quarterly reports")
    parser.add_argument("--start", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="End date (YYYY-MM-DD)")
    parser.add_argument("--quarter", action="append", default=[], help="Quarter, e.g. 2026-Q3 (repeatable)")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT))
    parser.add_argument("--deep", action="store_true")
    parser.add_argument("--fast", action="store_true")
    parser.add_argument("--no-images", action="store_true")
    parser.add_argument("--media-workers", type=int, default=8)
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {"generated_at": date.today().isoformat(), "entries": []}

    # Quarters first
    for spec in args.quarter:
        label, start, end, mid = quarter_bounds(spec)
        folder = quarter_folder(out_dir, label, start, end)
        folder.mkdir(parents=True, exist_ok=True)
        period = compute_period("quarter", mid)
        raw, semi = raw_semi_paths(folder, period)
        print(f"\n=== {spec} {start} → {end} ===", file=sys.stderr)
        if not (args.skip_existing and raw.exists()):
            cmd = [sys.executable, "fetch_deals.py", "--period", "quarter", "--date", mid.isoformat(),
                   "--out-dir", str(folder)]
            if args.deep:
                cmd.append("--deep")
            if args.fast:
                cmd.append("--fast")
            if args.refresh:
                cmd.append("--refresh")
            if run(cmd) != 0:
                manifest["entries"].append({"kind": label, "start": str(start), "end": str(end), "folder": str(folder), "status": "fetch_failed"})
                continue
        if not (args.skip_existing and semi.exists()):
            cmd = [sys.executable, "process_deals.py", str(raw), "-o", str(semi), "--out-dir", str(folder),
                   "--media-workers", str(args.media_workers)]
            if args.no_images:
                cmd.append("--no-images")
            if run(cmd) != 0:
                manifest["entries"].append({"kind": label, "start": str(start), "end": str(end), "folder": str(folder), "status": "process_failed"})
                continue
        processed = folder / f"{period.slug}-processed.json"
        if args.draft and not processed.exists():
            draft_enrich(semi, processed)
        if args.render and processed.exists():
            render_outputs(processed)
        manifest["entries"].append({"kind": label, "start": str(start), "end": str(end), "folder": str(folder),
                                    "raw": str(raw), "semi": str(semi), "processed": str(processed) if processed.exists() else None,
                                    "status": "ok"})

    # Weeks
    if args.start and args.end:
        start = date.fromisoformat(args.start)
        end = date.fromisoformat(args.end)
        for monday, sunday in week_dirs(start, end):
            iso = monday.isocalendar()
            folder = folder_for(out_dir, iso.year, iso.week, monday, sunday)
            folder.mkdir(parents=True, exist_ok=True)
            period = compute_period("week", monday)
            raw, semi = raw_semi_paths(folder, period)
            print(f"\n=== W{iso.week:02d} {monday} → {sunday} ===", file=sys.stderr)
            if not (args.skip_existing and raw.exists()):
                cmd = [sys.executable, "fetch_deals.py", "--period", "week", "--date", monday.isoformat(),
                       "--out-dir", str(folder)]
                if args.deep:
                    cmd.append("--deep")
                if args.fast:
                    cmd.append("--fast")
                if args.refresh:
                    cmd.append("--refresh")
                if run(cmd) != 0:
                    manifest["entries"].append({"kind": f"W{iso.week:02d}", "start": str(monday), "end": str(sunday), "folder": str(folder), "status": "fetch_failed"})
                    continue
            if not (args.skip_existing and semi.exists()):
                cmd = [sys.executable, "process_deals.py", str(raw), "-o", str(semi), "--out-dir", str(folder),
                       "--media-workers", str(args.media_workers)]
                if args.no_images:
                    cmd.append("--no-images")
                if run(cmd) != 0:
                    manifest["entries"].append({"kind": f"W{iso.week:02d}", "start": str(monday), "end": str(sunday), "folder": str(folder), "status": "process_failed"})
                    continue
            processed = folder / f"{period.slug}-processed.json"
            if args.draft and not processed.exists():
                draft_enrich(semi, processed)
            if args.render and processed.exists():
                render_outputs(processed)
            manifest["entries"].append({"kind": f"W{iso.week:02d}", "start": str(monday), "end": str(sunday), "folder": str(folder),
                                        "raw": str(raw), "semi": str(semi), "processed": str(processed) if processed.exists() else None,
                                        "status": "ok"})

    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    build_index(out_dir)
    print(f"\nManifest: {out_dir / 'manifest.json'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
