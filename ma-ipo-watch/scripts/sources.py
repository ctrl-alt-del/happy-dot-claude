#!/usr/bin/env python3
"""Source registry and query builders for the M&A & IPO Watch.

Sources are grouped by access method. Adding or disabling a source should only
require editing this file.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode


@dataclass
class FeedSource:
    name: str
    url: str
    language: str = "en"
    region: str = "global"
    tier: int = 2
    startup_focus: bool = False
    paywalled: bool = False

    def as_job(self) -> dict:
        return {
            "source": self.name,
            "type": "rss",
            "url": self.url,
            "language": self.language,
            "region": self.region,
            "tier": self.tier,
            "startup_focus": self.startup_focus,
            "paywalled": self.paywalled,
        }


RSS_FEEDS: list[FeedSource] = [
    FeedSource("TechCrunch", "https://techcrunch.com/feed/", tier=1),
    FeedSource("TechCrunch M&A", "https://techcrunch.com/tag/mergers-and-acquisitions/feed/", tier=1),
    FeedSource("TechCrunch Venture", "https://techcrunch.com/category/venture/feed/", tier=1, startup_focus=True),
    FeedSource("Crunchbase News", "https://news.crunchbase.com/feed/", tier=1, startup_focus=True),
    FeedSource("CB Insights", "https://www.cbinsights.com/research/feed/", tier=2, startup_focus=True),
    FeedSource("StrictlyVC", "https://strictlyvc.com/feed/", tier=2, startup_focus=True),
    FeedSource("Newcomer", "https://www.newcomer.co/feed", tier=2, startup_focus=True),
    FeedSource("Memos", "https://memos.substack.com/feed", tier=2, startup_focus=True),
    FeedSource("The Information", "https://www.theinformation.com/feed", tier=1, startup_focus=True, paywalled=True),
    FeedSource("Tech.eu", "https://tech.eu/feed/", region="europe", tier=2, startup_focus=True),
    FeedSource("Sifted", "https://sifted.eu/feed", region="europe", tier=2, startup_focus=True),
    FeedSource("Tech in Asia", "https://www.techinasia.com/feed", region="asia", tier=2, startup_focus=True),
    FeedSource("e27", "https://e27.co/feed/", region="asia", tier=2, startup_focus=True),
    FeedSource("TechNode", "https://technode.com/feed/", language="en", region="china", tier=1, startup_focus=True),
    FeedSource("Pandaily", "https://pandaily.com/feed/", language="en", region="china", tier=1, startup_focus=True),
    FeedSource("SCMP Business", "https://www.scmp.com/rss/91/feed", language="en", region="china", tier=1),
    FeedSource("CNBC M&A", "https://www.cnbc.com/id/10000664/device/rss/rss.html", tier=1),
    FeedSource("Nasdaq IPOs", "https://www.nasdaq.com/feed/rssoutbound?category=IPOs", tier=1),
    FeedSource("Axios", "https://api.axios.com/feed/", tier=2),
    FeedSource("WSJ Tech", "https://feeds.a.dj.com/rss/RSSWSJD.xml", tier=1, paywalled=True),
    FeedSource("Fortune", "https://fortune.com/feed/", tier=2),
]


EN_MA = (
    '(acquisition OR acquires OR acquired OR "to acquire" OR merger OR "merge with" '
    "OR buyout OR takeover OR \"stake acquisition\" OR carve-out OR divestiture)"
)
EN_IPO = (
    '(IPO OR "initial public offering" OR "goes public" OR "public listing" '
    'OR "direct listing" OR "S-1" OR "F-1" OR "files for IPO" OR "prices IPO")'
)
EN_OTHER = (
    '("secondary sale" OR "tender offer" OR "PE buyout" OR "private equity" '
    'OR "management buyout" OR "SPAC merger" OR "reverse merger" OR "asset sale" '
    'OR "acqui-hire" OR "shuts down" OR "winds down" OR liquidation OR recapitalization)'
)
EN_BAY = (
    '("Bay Area" OR "Silicon Valley" OR "San Francisco" OR "Palo Alto" OR "San Jose" '
    'OR "Mountain View" OR "Menlo Park" OR Oakland OR Berkeley) '
    "(acquisition OR IPO OR merger OR buyout)"
)
EN_CHINA = (
    '(China OR Chinese OR "Hong Kong") '
    '(acquisition OR IPO OR merger OR buyout OR "goes public")'
)
EN_STARTUP = (
    '(startup OR "VC-backed" OR "venture-backed") '
    "(acquisition OR IPO OR exit)"
)
EN_SECTOR = (
    '(AI OR "artificial intelligence" OR fintech OR biotech OR climate OR semiconductor OR SaaS) '
    "(acquisition OR IPO)"
)

ZH_MA = (
    "(收购 OR 并购 OR 合并 OR 私有化 OR 退市 OR 借壳 OR 股权转让 OR 出售股权 OR 剥离 OR 分拆)"
)
ZH_IPO = (
    "(IPO OR 上市 OR 首次公开募股 OR 招股书 OR 过会 OR 递表 OR 挂牌 OR 公开发行)"
)
ZH_OTHER = (
    "(老股转让 OR 要约收购 OR 管理层收购 OR 私募股权 OR 特殊目的收购公司 "
    "OR 借壳上市 OR 资产出售 OR 清算 OR 破产重整)"
)
ZH_SECTOR = (
    "(人工智能 OR 科技 OR 互联网 OR 半导体 OR 新能源 OR 生物医药) "
    "(收购 OR 并购 OR 上市)"
)

SITE_QUERIES = [
    ("PitchBook", 'site:pitchbook.com/news (acquisition OR IPO OR merger OR buyout)', "en", 1, "global"),
    ("Crunchbase News (search)", 'site:news.crunchbase.com (acquisition OR IPO OR merger OR buyout)', "en", 1, "global"),
    ("StrictlyVC (search)", 'site:strictlyvc.com (acquisition OR IPO OR merger)', "en", 2, "global"),
    ("Fortune Term Sheet", 'site:fortune.com "Term Sheet" (acquisition OR IPO)', "en", 2, "global"),
    ("Axios Pro Rata", 'site:axios.com "Pro Rata" (acquisition OR IPO)', "en", 2, "global"),
    ("The Information (search)", 'site:theinformation.com (acquisition OR IPO OR merger)', "en", 1, "global"),
    ("Dealroom", 'site:dealroom.co (acquisition OR IPO OR merger)', "en", 2, "global"),
    ("36Kr", "site:36kr.com (收购 OR 并购 OR 上市)", "zh", 1, "china"),
    ("Caixin", "site:caixin.com (收购 OR 并购 OR 上市)", "zh", 1, "china"),
    ("Yicai", "site:yicai.com (收购 OR 并购 OR 上市)", "zh", 2, "china"),
    ("IT Juzi", "site:itjuzi.com (收购 OR 并购 OR 上市)", "zh", 2, "china"),
    ("Huxiu", "site:huxiu.com (收购 OR 并购 OR 上市)", "zh", 2, "china"),
]

# Bing's RSS endpoint is less tolerant of long boolean queries; use short
# terms and let the processor dedup/classify. It is a supplement, not primary.
BING_QUERIES = [
    ("Bing acquisition", "acquisition", "en"),
    ("Bing merger", "merger", "en"),
    ("Bing IPO", "IPO", "en"),
    ("Bing buyout", "buyout", "en"),
    ("Bing 收购", "收购", "zh"),
    ("Bing 并购", "并购", "zh"),
    ("Bing 上市", "上市", "zh"),
]

HN_TERMS = ["acquisition", "acquires", "merger", "IPO", "buyout", "goes public", "SPAC", "secondary sale"]

SEC_QUERIES = [
    ("SEC S-1", '"S-1"', "S-1", "en"),
    ("SEC F-1", '"F-1"', "F-1", "en"),
    ("SEC 8-K Item 2.01", '"Item 2.01"', "8-K", "en"),
]


def week_windows(start: date, end: date, days: int = 7) -> list[tuple[date, date]]:
    windows: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        w_end = min(cursor + timedelta(days=days - 1), end)
        windows.append((cursor, w_end))
        if w_end >= end:
            break
        cursor = w_end - timedelta(days=1)  # 1-day overlap
    return windows


def _date_clause(start: date, end: date) -> str:
    return f"after:{start.isoformat()} before:{(end + timedelta(days=1)).isoformat()}"


def google_news_url(query: str, language: str, start: date, end: date) -> str:
    if language == "zh":
        params = {"q": f"{query} {_date_clause(start, end)}", "hl": "zh-CN", "gl": "CN", "ceid": "CN:zh-Hans"}
    else:
        params = {"q": f"{query} {_date_clause(start, end)}", "hl": "en-US", "gl": "US", "ceid": "US:en"}
    return "https://news.google.com/rss/search?" + urlencode(params)


def bing_news_url(query: str, language: str) -> str:
    # Do not set setmkt for Chinese: Bing's RSS endpoint returns zero entries
    # when the market is forced. The query language is enough.
    params = {"q": query, "format": "RSS"}
    return "https://www.bing.com/news/search?" + urlencode(params)


def hn_url(term: str, start: date, end: date) -> str:
    start_ts = int(datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc).timestamp())
    end_ts = int(datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp())
    params = {
        "query": term,
        "tags": "story",
        "numericFilters": f"created_at_i>{start_ts},created_at_i<{end_ts}",
        "hitsPerPage": "50",
    }
    return "https://hn.algolia.com/api/v1/search_by_date?" + urlencode(params)


def sec_url(query: str, form: str, start: date, end: date) -> str:
    params = {
        "q": query,
        "dateRange": "custom",
        "startdt": start.isoformat(),
        "enddt": end.isoformat(),
        "forms": form,
    }
    return "https://efts.sec.gov/LATEST/search-index?" + urlencode(params)


def build_jobs(start: date, end: date, deep: bool = False) -> list[dict]:
    """Build all fetch jobs for a period.

    Broad Google News queries are windowed so historical periods do not collapse
    into a single 100-result page. Site queries, HN, and SEC cover the whole
    period in one request each.
    """
    jobs: list[dict] = [feed.as_job() for feed in RSS_FEEDS]

    windows = week_windows(start, end, days=7)
    broad_en = [("Google M&A", EN_MA), ("Google IPO", EN_IPO), ("Google Other exits", EN_OTHER),
                ("Google Bay Area", EN_BAY), ("Google China", EN_CHINA), ("Google startups", EN_STARTUP)]
    broad_zh = [("Google 中文并购", ZH_MA), ("Google 中文IPO", ZH_IPO), ("Google 中文其他退出", ZH_OTHER)]
    if deep:
        broad_en.append(("Google sectors", EN_SECTOR))
        broad_zh.append(("Google 中文行业", ZH_SECTOR))

    for w_start, w_end in windows:
        for name, query in broad_en:
            jobs.append({
                "source": name, "type": "google_news", "url": google_news_url(query, "en", w_start, w_end),
                "language": "en", "region": "global", "tier": 2, "startup_focus": name == "Google startups",
                "window_start": w_start.isoformat(), "window_end": w_end.isoformat(), "query": query,
            })
        for name, query in broad_zh:
            jobs.append({
                "source": name, "type": "google_news", "url": google_news_url(query, "zh", w_start, w_end),
                "language": "zh", "region": "china", "tier": 2, "startup_focus": False,
                "window_start": w_start.isoformat(), "window_end": w_end.isoformat(), "query": query,
            })
        for name, query, lang in BING_QUERIES:
            jobs.append({
                "source": name, "type": "bing_news", "url": bing_news_url(query, lang),
                "language": lang, "region": "china" if lang == "zh" else "global", "tier": 3,
                "startup_focus": False,
                "window_start": w_start.isoformat(), "window_end": w_end.isoformat(), "query": query,
            })

    for name, query, lang, tier, region in SITE_QUERIES:
        jobs.append({
            "source": name, "type": "google_news", "url": google_news_url(query, lang, start, end),
            "language": lang, "region": region, "tier": tier, "startup_focus": True,
            "window_start": start.isoformat(), "window_end": end.isoformat(), "query": query,
        })

    for term in HN_TERMS:
        jobs.append({
            "source": f"Hacker News · {term}", "type": "hn_algolia", "url": hn_url(term, start, end),
            "language": "en", "region": "global", "tier": 3, "startup_focus": True,
            "window_start": start.isoformat(), "window_end": end.isoformat(), "query": term,
        })

    for name, query, form, lang in SEC_QUERIES:
        jobs.append({
            "source": name, "type": "sec_edgar", "url": sec_url(query, form, start, end),
            "language": lang, "region": "us_other", "tier": 1, "startup_focus": False,
            "window_start": start.isoformat(), "window_end": end.isoformat(), "query": query, "form": form,
        })

    return jobs


def source_names(jobs: list[dict]) -> list[str]:
    return sorted({j["source"] for j in jobs})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="List source jobs for a date range")
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--deep", action="store_true")
    args = parser.parse_args()
    s = date.fromisoformat(args.start)
    e = date.fromisoformat(args.end)
    jobs = build_jobs(s, e, args.deep)
    print(f"{len(jobs)} jobs from {len(source_names(jobs))} sources")
    for job in jobs[:10]:
        print(job["source"], job["type"], job["url"][:120])
