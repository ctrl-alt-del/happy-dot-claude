#!/usr/bin/env python3
"""Fetch global M&A, IPO, and exit news for a chosen period.

Usage:
    python3 fetch_deals.py --period week
    python3 fetch_deals.py --period quarter --date 2026-11-11 --complete
    python3 fetch_deals.py --start 2026-01-01 --end 2026-03-31 --deep
    python3 fetch_deals.py --period week --no-images --no-sec --no-bing

Output: ~/Desktop/ma-ipo-watch/<slug>-raw.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import feedparser
import requests
from dateutil import parser as date_parser

from sources import build_jobs

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
SEC_UA = "ma-ipo-watch/1.0 (research; contact: local-user@example.com)"

DEAL_WORDS_EN = re.compile(
    r"\b(acqui(?:re|res|red|sition)|merger|merge[ds]?|buyout|takeover|"
    r"ipo|initial public offering|goes public|public listing|direct listing|"
    r"spac|reverse merger|asset sale|carve-?out|divest(?:iture|s|ed)?|"
    r"secondary sale|tender offer|management buyout|shutdown|shuts? down|"
    r"winds? down|liquidat(?:e|es|ed|ion)|recapitaliz(?:e|es|ed|ation)|"
    r"exit|s-1|f-1|8-k|item 2\.01)\b",
    re.I,
)
DEAL_WORDS_ZH = re.compile(
    r"(收购|并购|合并|上市|IPO|私有化|退市|借壳|股权转让|出售股权|剥离|分拆|"
    r"要约收购|管理层收购|私募股权|SPAC|资产出售|清算|破产重整|关停|退出)"
)
NOISE_TITLE = re.compile(
    r"\b(user acquisition|customer acquisition|talent acquisition|acquisition cost|"
    r"acquisition fund|acquisition award|acquisition program|how to|guide|"
    r"list of|top \d+|stock analysis|price target|should you buy|what is|explained)\b",
    re.I,
)
NOISE_TITLE_ZH = re.compile(
    r"(用户获取|获客成本|人才招聘|购房|房地产|矿产|石油|天然气|股市分析|股价|目标价|"
    r"买入评级|什么是|如何|指南|盘点|榜单|加密|数字货币|NFT)"
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


@dataclass
class Period:
    type: str
    start: date
    end: date
    label: str
    slug: str
    anchor: date

    def as_dict(self) -> dict:
        return {
            "type": self.type,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "label": self.label,
            "slug": self.slug,
            "anchor": self.anchor.isoformat(),
        }


def _last_day_of_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def _quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    start_month = (quarter - 1) * 3 + 1
    end_month = start_month + 2
    return (
        date(year, start_month, 1),
        date(year, end_month, _last_day_of_month(year, end_month)),
    )


def _half_bounds(year: int, half: int) -> tuple[date, date]:
    if half == 1:
        return date(year, 1, 1), date(year, 6, 30)
    return date(year, 7, 1), date(year, 12, 31)


def _week_bounds(anchor: date) -> tuple[date, date]:
    start = anchor - timedelta(days=anchor.weekday())
    return start, start + timedelta(days=6)


def _shift_period(period: Period) -> tuple[date, date]:
    """Return the previous complete period bounds."""
    if period.type == "week":
        s = period.start - timedelta(days=7)
        return s, s + timedelta(days=6)
    if period.type == "month":
        y, m = period.start.year, period.start.month
        if m == 1:
            y, m = y - 1, 12
        else:
            m -= 1
        return date(y, m, 1), date(y, m, _last_day_of_month(y, m))
    if period.type == "quarter":
        q = (period.start.month - 1) // 3 + 1
        y = period.start.year
        if q == 1:
            y, q = y - 1, 4
        else:
            q -= 1
        return _quarter_bounds(y, q)
    if period.type == "half":
        h = 1 if period.start.month <= 6 else 2
        y = period.start.year
        if h == 1:
            y, h = y - 1, 2
        else:
            h = 1
        return _half_bounds(y, h)
    if period.type == "year":
        return date(period.start.year - 1, 1, 1), date(period.start.year - 1, 12, 31)
    return period.start, period.end


def _label(period_type: str, start: date, end: date) -> str:
    if period_type == "week":
        week = start.isocalendar().week
        return f"{start.year} 年第 {week} 周（{start.month}月{start.day}日–{end.month}月{end.day}日）"
    if period_type == "month":
        return f"{start.year} 年 {start.month} 月"
    if period_type == "quarter":
        q = (start.month - 1) // 3 + 1
        return f"{start.year} 年第{'一二三四'[q - 1]}季度"
    if period_type == "half":
        h = "上" if start.month <= 6 else "下"
        return f"{start.year} 年{h}半年"
    if period_type == "year":
        return f"{start.year} 年"
    return f"{start.year}年{start.month}月{start.day}日–{end.month}月{end.day}日"


def _slug(period_type: str, start: date, end: date) -> str:
    if period_type == "week":
        return f"{start.isoformat()}_{end.isoformat()}"
    if period_type == "month":
        return f"{start.year}-{start.month:02d}"
    if period_type == "quarter":
        return f"{start.year}-Q{(start.month - 1) // 3 + 1}"
    if period_type == "half":
        return f"{start.year}-H{1 if start.month <= 6 else 2}"
    if period_type == "year":
        return f"{start.year}"
    return f"{start.isoformat()}_{end.isoformat()}"


def compute_period(
    period_type: str,
    anchor: date,
    start: date | None = None,
    end: date | None = None,
    complete: bool = False,
) -> Period:
    if period_type == "custom":
        if not start or not end:
            raise ValueError("--start and --end are required for --period custom")
        if start > end:
            raise ValueError("--start must be <= --end")
        return Period("custom", start, end, _label("custom", start, end), _slug("custom", start, end), anchor)

    today = date.today()
    if period_type == "week":
        p_start, p_end = _week_bounds(anchor)
    elif period_type == "month":
        p_start = date(anchor.year, anchor.month, 1)
        p_end = date(anchor.year, anchor.month, _last_day_of_month(anchor.year, anchor.month))
    elif period_type == "quarter":
        q = (anchor.month - 1) // 3 + 1
        p_start, p_end = _quarter_bounds(anchor.year, q)
    elif period_type == "half":
        p_start, p_end = _half_bounds(anchor.year, 1 if anchor.month <= 6 else 2)
    elif period_type == "year":
        p_start, p_end = date(anchor.year, 1, 1), date(anchor.year, 12, 31)
    else:
        raise ValueError(f"unknown period: {period_type}")

    p = Period(period_type, p_start, p_end, _label(period_type, p_start, p_end), _slug(period_type, p_start, p_end), anchor)
    if complete:
        p_start, p_end = _shift_period(p)
        p = Period(period_type, p_start, p_end, _label(period_type, p_start, p_end), _slug(period_type, p_start, p_end), anchor)
        return p

    # If the period is historical, use the full period. If it contains today,
    # stop at today so the brief does not claim future coverage.
    if p_start > today:
        raise ValueError("period starts in the future")
    if p_end > today:
        p.end = today
        p.label = _label(period_type, p.start, p.end)
    return p


def parse_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, time.struct_time):
        return datetime(*value[:6], tzinfo=timezone.utc)
    if isinstance(value, tuple) and len(value) >= 6:
        return datetime(*value[:6], tzinfo=timezone.utc)
    text = str(value).strip()
    if not text:
        return None
    try:
        dt = parsedate_to_datetime(text)
    except Exception:
        try:
            dt = date_parser.parse(text)
        except Exception:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def is_chinese(text: str) -> bool:
    if not text:
        return False
    cjk = len(CJK_RE.findall(text))
    return cjk / max(1, len(re.sub(r"\s+", "", text))) > 0.2


def strip_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<script.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#39;", "'", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def first_image(entry: Any, summary_html: str = "") -> str:
    # feedparser media fields
    for key in ("media_content", "media_thumbnail"):
        for media in entry.get(key) or []:
            url = media.get("url")
            if url:
                return url
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image/"):
            return link.get("href")
    for enclosure in entry.get("enclosures") or []:
        if str(enclosure.get("type", "")).startswith("image/"):
            return enclosure.get("href") or enclosure.get("url")
    m = re.search(r"<img[^>]+src=[\"']([^\"']+)[\"']", summary_html or "", re.I)
    if m:
        return m.group(1)
    return ""


def has_deal_signal(text: str) -> bool:
    return bool(DEAL_WORDS_EN.search(text) or DEAL_WORDS_ZH.search(text))


def is_noise(title: str) -> bool:
    return bool(NOISE_TITLE.search(title) or NOISE_TITLE_ZH.search(title))


def clean_title(title: str, publisher: str = "") -> str:
    title = strip_html(title)
    title = re.sub(r"\s+", " ", title).strip()
    # Do not strip a filing suffix from SEC titles.
    if re.search(r"(filing|s-1|f-1|8-k|item 2\.01)", title, re.I):
        return title
    if publisher:
        for sep in (" - ", " | ", " – ", " — "):
            suffix = f"{sep}{publisher}"
            if title.endswith(suffix):
                title = title[: -len(suffix)].strip()
    # Google News often appends " - Publisher" even when source metadata exists.
    title = re.sub(r"\s+[-|–—]\s+[^-|–—]{2,50}$", "", title).strip()
    return title


def make_item(
    *,
    title: str,
    url: str,
    source: str,
    published: datetime | None,
    snippet: str,
    language: str,
    raw_source: str,
    source_tier: int = 3,
    startup_focus: bool = False,
    paywalled: bool = False,
    image_url: str = "",
    hn: dict | None = None,
    extra: dict | None = None,
) -> dict:
    title = clean_title(title, source)
    snippet = strip_html(snippet)
    if not language:
        language = "zh" if is_chinese(f"{title} {snippet}") else "en"
    published_at = published.isoformat() if published else None
    item = {
        "title": title,
        "url": url,
        "source": source,
        "publisher": source,
        "published_at": published_at,
        "date": published.date().isoformat() if published else None,
        "language": language,
        "snippet": snippet[:1200],
        "raw_source": raw_source,
        "source_tier": source_tier,
        "startup_focus": startup_focus,
        "paywalled": paywalled,
        "image_url": image_url,
        "hn": hn or {},
        "company_guess": "",
    }
    if extra:
        item.update(extra)
    return item


def parse_rss(content: bytes, job: dict) -> list[dict]:
    parsed = feedparser.parse(content)
    items: list[dict] = []
    for entry in parsed.entries:
        title = entry.get("title", "")
        link = entry.get("link", "")
        if not title or not link:
            continue
        published = parse_dt(entry.get("published") or entry.get("updated") or entry.get("created"))
        summary_html = entry.get("summary", "") or ""
        if not summary_html and entry.get("content"):
            summary_html = entry["content"][0].get("value", "")
        snippet = strip_html(summary_html)
        source_name = job["source"]
        # Google News RSS includes the publisher in entry.source.
        if job["type"] == "google_news":
            src = entry.get("source") or {}
            if isinstance(src, dict) and src.get("title"):
                source_name = src["title"]
        item = make_item(
            title=title,
            url=link,
            source=source_name,
            published=published,
            snippet=snippet,
            language=job.get("language", "en"),
            raw_source=job["type"],
            source_tier=job.get("tier", 3),
            startup_focus=job.get("startup_focus", False),
            paywalled=job.get("paywalled", False),
            image_url=first_image(entry, summary_html),
            extra={"job_source": job["source"], "window_start": job.get("window_start"), "window_end": job.get("window_end")},
        )
        if not item["date"]:
            continue
        items.append(item)
    return items


def parse_hn(content: bytes, job: dict) -> list[dict]:
    try:
        data = json.loads(content)
    except Exception:
        return []
    items: list[dict] = []
    for hit in data.get("hits", []):
        title = strip_html(hit.get("title") or "")
        if not title or is_noise(title) or not has_deal_signal(title):
            continue
        if re.match(r"^(Ask HN|Show HN|Tell HN|Launch HN)", title, re.I) and not has_deal_signal(title):
            continue
        link = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
        published = parse_dt(hit.get("created_at"))
        hn = {
            "points": int(hit.get("points") or 0),
            "comments": int(hit.get("num_comments") or 0),
            "url": f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
        }
        items.append(make_item(
            title=title,
            url=link,
            source="Hacker News",
            published=published,
            snippet=strip_html(hit.get("story_text") or ""),
            language="en",
            raw_source="hn_algolia",
            source_tier=3,
            startup_focus=True,
            image_url="",
            hn=hn,
            extra={"job_source": job["source"], "query": job.get("query")},
        ))
    return items


def parse_sec(content: bytes, job: dict) -> list[dict]:
    try:
        data = json.loads(content)
    except Exception:
        return []
    items: list[dict] = []
    for hit in data.get("hits", {}).get("hits", []):
        src = hit.get("_source", {}) or {}
        display_names = src.get("display_names") or []
        title = display_names[0] if display_names else f"SEC {job.get('form', '')} filing"
        title = re.sub(r"\s*\(CIK\s*\d+\)", "", title).strip()
        form = src.get("form_type") or job.get("form") or "filing"
        title = f"{title} — {form} filing"
        file_date = src.get("file_date") or ""
        published = parse_dt(file_date)
        snippet = strip_html(src.get("file_description") or "")
        ciks = src.get("ciks") or []
        _id = hit.get("_id") or ""
        url = "https://www.sec.gov/"
        if ciks and ":" in _id:
            accession, filename = _id.split(":", 1)
            cik = str(int(ciks[0])) if str(ciks[0]).isdigit() else str(ciks[0])
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{filename}"
        items.append(make_item(
            title=title,
            url=url,
            source="SEC EDGAR",
            published=published,
            snippet=snippet,
            language="en",
            raw_source="sec_edgar",
            source_tier=1,
            startup_focus=False,
            extra={"job_source": job["source"], "form": form, "accession": _id},
        ))
    return items


def fetch_job(job: dict, cache_dir: Path, refresh: bool = False) -> tuple[dict, list[dict], str | None]:
    label = f"{job['type']}:{job['source']}:{job.get('window_start','')}:{job.get('window_end','')}"
    key = hashlib.sha256(label.encode() + job["url"].encode()).hexdigest()[:20]
    cache_path = cache_dir / f"{key}.cache"
    content: bytes | None = None
    if cache_path.exists() and not refresh:
        try:
            content = cache_path.read_bytes()
        except Exception:
            content = None
    if content is None:
        headers = {"User-Agent": SEC_UA if job["type"] == "sec_edgar" else UA}
        if job["type"] == "sec_edgar":
            headers["Accept"] = "application/json"
        last_err = None
        for attempt in range(2):
            try:
                resp = requests.get(job["url"], headers=headers, timeout=18)
                if resp.status_code == 429:
                    time.sleep(2 + attempt * 2)
                    continue
                resp.raise_for_status()
                content = resp.content
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_bytes(content)
                break
            except Exception as exc:
                last_err = exc
                time.sleep(1 + attempt)
        if content is None:
            return job, [], f"{type(last_err).__name__}: {last_err}" if last_err else "fetch failed"

    try:
        if job["type"] in ("rss", "google_news", "bing_news"):
            items = parse_rss(content, job)
        elif job["type"] == "hn_algolia":
            items = parse_hn(content, job)
        elif job["type"] == "sec_edgar":
            items = parse_sec(content, job)
        else:
            items = []
        return job, items, None
    except Exception as exc:
        return job, [], f"parse error: {type(exc).__name__}: {exc}"


def fix_bing_url(url: str) -> str:
    if "bing.com/news/apiclick.aspx" not in url:
        return url
    try:
        qs = parse_qs(urlparse(url).query)
        return qs.get("url", [url])[0]
    except Exception:
        return url


def postprocess(items: list[dict], period: Period, include_rumors: bool = False) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for item in items:
        item["url"] = fix_bing_url(item["url"])
        if not item.get("date"):
            continue
        try:
            d = date.fromisoformat(item["date"])
        except Exception:
            continue
        if not (period.start <= d <= period.end):
            continue
        title = item.get("title", "")
        snippet = item.get("snippet", "")
        if not has_deal_signal(f"{title} {snippet}"):
            continue
        if is_noise(title):
            continue
        if not include_rumors and re.search(r"\b(rumou?r|reportedly|sources say|in talks|weighs?)\b", title, re.I):
            # Keep reported items; the processor labels them. Only drop explicit
            # speculation if it has no concrete deal verb.
            if not re.search(r"\b(acquire|merger|ipo|buyout|takeover|sale)\b", title, re.I):
                continue
        key = re.sub(r"\W+", "", (title or "").lower())[:120]
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch M&A / IPO / exit news")
    parser.add_argument("--period", default="week", choices=["week", "month", "quarter", "half", "year", "custom"])
    parser.add_argument("--date", default=None, help="Anchor date (YYYY-MM-DD), default today")
    parser.add_argument("--start", default=None, help="Custom start date")
    parser.add_argument("--end", default=None, help="Custom end date")
    parser.add_argument("--complete", action="store_true", help="Use the previous complete period")
    parser.add_argument("--deep", action="store_true", help="More query variants")
    parser.add_argument("--no-images", action="store_true", help="Accepted for compatibility; media is fetched during processing")
    parser.add_argument("--include-rumors", action="store_true")
    parser.add_argument("--no-sec", action="store_true")
    parser.add_argument("--no-bing", action="store_true")
    parser.add_argument("--no-hn", action="store_true")
    parser.add_argument("--fast", action="store_true", help="Skip SEC/Bing/HN and use more workers")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--refresh", action="store_true", help="Ignore response cache")
    parser.add_argument("--out-dir", default=str(Path.home() / "Desktop" / "ma-ipo-watch"))
    parser.add_argument("--lang", default="zh", choices=["zh", "en"])
    args = parser.parse_args()

    if args.fast:
        args.no_sec = True
        args.no_bing = True
        args.no_hn = True
        args.workers = max(args.workers, 16)
    if args.start or args.end:
        args.period = "custom"
    anchor = date.fromisoformat(args.date) if args.date else date.today()
    start = date.fromisoformat(args.start) if args.start else None
    end = date.fromisoformat(args.end) if args.end else None
    try:
        period = compute_period(args.period, anchor, start, end, args.complete)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(os.path.expanduser(args.out_dir))
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = out_dir / ".cache" / "raw"
    cache_dir.mkdir(parents=True, exist_ok=True)

    jobs = build_jobs(period.start, period.end, deep=args.deep)
    if args.no_sec:
        jobs = [j for j in jobs if j["type"] != "sec_edgar"]
    if args.no_bing:
        jobs = [j for j in jobs if j["type"] != "bing_news"]
    if args.no_hn:
        jobs = [j for j in jobs if j["type"] != "hn_algolia"]

    print(f"Period: {period.label} ({period.start} → {period.end})", file=sys.stderr)
    print(f"Fetching {len(jobs)} jobs from {len({j['source'] for j in jobs})} sources...", file=sys.stderr)
    t_fetch = time.perf_counter()

    all_items: list[dict] = []
    health: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=max(2, args.workers)) as pool:
        futures = {pool.submit(fetch_job, job, cache_dir, args.refresh): job for job in jobs}
        for future in as_completed(futures):
            job, items, error = future.result()
            name = job["source"]
            h = health.setdefault(name, {"name": name, "type": job["type"], "status": "ok", "items": 0, "errors": []})
            if error:
                h["status"] = "partial" if items else "failed"
                h["errors"].append(error)
            h["items"] += len(items)
            all_items.extend(items)

    all_items = postprocess(all_items, period, include_rumors=args.include_rumors)
    all_items.sort(key=lambda x: (x.get("date") or "", x.get("source_tier", 3)))

    raw = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "period": period.as_dict(),
        "lang": args.lang,
        "jobs_count": len(jobs),
        "source_health": sorted(health.values(), key=lambda x: x["name"]),
        "items": all_items,
    }
    out_path = out_dir / f"{period.slug}-raw.json"
    out_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2))
    ok = sum(1 for h in health.values() if h["status"] == "ok")
    failed = sum(1 for h in health.values() if h["status"] == "failed")
    print(f"Saved {len(all_items)} items → {out_path}", file=sys.stderr)
    print(f"Sources: {ok} ok, {failed} failed, {len(health) - ok - failed} partial", file=sys.stderr)
    print(f"Fetch time: {time.perf_counter() - t_fetch:.1f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
