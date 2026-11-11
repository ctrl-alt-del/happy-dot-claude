# Sources & Query Configuration

Configuration and implementation notes for the M&A & IPO Watch source layer.
The executable registry lives in `scripts/sources.py`; this file explains the
choices and how to extend them.

## Contents

1. Source philosophy
2. RSS feeds
3. Google News query matrix
4. Bing News
5. Hacker News
6. SEC EDGAR
7. Google News site queries
8. Negative filters
9. Region keywords
10. Sector keywords
11. Source tiers
12. Health and rate limits

## 1. Source philosophy

- Prefer **public, no-key sources**. No paid APIs are required.
- Use **Google News** for breadth and **curated RSS** for quality.
- Use **SEC EDGAR** for authoritative US filings; never infer a filing from a
  news headline alone.
- Use **Hacker News** as a community-interest signal, not as a primary source.
- Use **PitchBook / Crunchbase / The Information** headlines and snippets even
  when the full article is paywalled; label them as paywalled.
- Treat Chinese sources separately: 36Kr, Caixin, Yicai, IT Juzi, and Huxiu are
  reached through Google News site queries because their direct feeds are
  blocked or unstable.
- Never scrape paywalled article bodies. Headline + snippet is enough for a
  summary; the agent may open the public article when needed.

## 2. RSS feeds

| Name | URL | Language | Tier | Notes |
|---|---|---|---|---|
| TechCrunch | `https://techcrunch.com/feed/` | en | 1 | General tech |
| TechCrunch M&A | `https://techcrunch.com/tag/mergers-and-acquisitions/feed/` | en | 1 | M&A |
| TechCrunch Venture | `https://techcrunch.com/category/venture/feed/` | en | 1 | VC/startups |
| Crunchbase News | `https://news.crunchbase.com/feed/` | en | 1 | Startup deals/IPO analysis |
| CB Insights | `https://www.cbinsights.com/research/feed/` | en | 2 | Startup/VC research |
| StrictlyVC | `https://strictlyvc.com/feed/` | en | 2 | Daily VC roundup |
| Newcomer | `https://www.newcomer.co/feed` | en | 2 | VC/startup deep dives |
| Memos | `https://memos.substack.com/feed` | en | 2 | Startup funding news |
| The Information | `https://www.theinformation.com/feed` | en | 1 | Paywalled; headline/snippet only |
| Tech.eu | `https://tech.eu/feed/` | en | 2 | European startups |
| Sifted | `https://sifted.eu/feed` | en | 2 | European startups/VC |
| Tech in Asia | `https://www.techinasia.com/feed` | en | 2 | Asia startups |
| e27 | `https://e27.co/feed/` | en | 2 | Southeast Asia startups |
| TechNode | `https://technode.com/feed/` | en | 1 | China tech |
| Pandaily | `https://pandaily.com/feed/` | en | 1 | China tech |
| SCMP Business | `https://www.scmp.com/rss/91/feed` | en | 1 | China/HK business |
| CNBC M&A | `https://www.cnbc.com/id/10000664/device/rss/rss.html` | en | 1 | US deals |
| Nasdaq IPOs | `https://www.nasdaq.com/feed/rssoutbound?category=IPOs` | en | 1 | IPO news |
| Axios | `https://api.axios.com/feed/` | en | 2 | Filter for Pro Rata/deal terms |
| WSJ Tech | `https://feeds.a.dj.com/rss/RSSWSJD.xml` | en | 1 | Paywalled; headline/snippet |
| Fortune | `https://fortune.com/feed/` | en | 2 | Filter for Term Sheet/deal terms |

### Adding a feed

Add a `FeedSource(...)` entry in `scripts/sources.py`. The fetcher handles RSS
parsing, image extraction, date filtering, and source-health reporting.

## 3. Google News query matrix

Google News RSS returns up to ~100 items per query. Broad queries are split into
7-day windows for periods longer than two weeks. Site queries cover the whole
period in one request.

Base URL:

```
https://news.google.com/rss/search?q=<query>&hl=<hl>&gl=<gl>&ceid=<ceid>
```

English: `hl=en-US&gl=US&ceid=US:en`
Chinese: `hl=zh-CN&gl=CN&ceid=CN:zh-Hans`

Date clauses: `after:YYYY-MM-DD before:YYYY-MM-DD` (use `end + 1 day` for
`before`).

### English queries

**M&A**
```
(acquisition OR acquires OR acquired OR "to acquire" OR merger OR "merge with"
 OR buyout OR takeover OR "stake acquisition" OR carve-out OR divestiture)
```

**IPO**
```
(IPO OR "initial public offering" OR "goes public" OR "public listing"
 OR "direct listing" OR "S-1" OR "F-1" OR "files for IPO" OR "prices IPO")
```

**Other exits**
```
("secondary sale" OR "tender offer" OR "PE buyout" OR "private equity"
 OR "management buyout" OR "SPAC merger" OR "reverse merger" OR "asset sale"
 OR "acqui-hire" OR "shuts down" OR "winds down" OR liquidation OR recapitalization)
```

**Bay Area**
```
("Bay Area" OR "Silicon Valley" OR "San Francisco" OR "Palo Alto" OR "San Jose"
 OR "Mountain View" OR "Menlo Park" OR Oakland OR Berkeley)
(acquisition OR IPO OR merger OR buyout)
```

**China**
```
(China OR Chinese OR "Hong Kong")
(acquisition OR IPO OR merger OR buyout OR "goes public")
```

**Startup focus**
```
(startup OR "VC-backed" OR "venture-backed")
(acquisition OR IPO OR exit)
```

### Chinese queries

**M&A**
```
(收购 OR 并购 OR 合并 OR 私有化 OR 退市 OR 借壳 OR 股权转让
 OR 出售股权 OR 剥离 OR 分拆)
```

**IPO**
```
(IPO OR 上市 OR 首次公开募股 OR 招股书 OR 过会 OR 递表 OR 挂牌 OR 公开发行)
```

**Other exits**
```
(老股转让 OR 要约收购 OR 管理层收购 OR 私募股权 OR 特殊目的收购公司
 OR 借壳上市 OR 资产出售 OR 清算 OR 破产重整)
```

**Sector (deep mode)**
```
(人工智能 OR 科技 OR 互联网 OR 半导体 OR 新能源 OR 生物医药)
(收购 OR 并购 OR 上市)
```

## 4. Bing News

```
https://www.bing.com/news/search?q=<query>&format=RSS
```

Bing returns direct article URLs inside the `apiclick.aspx?url=...` parameter.
The fetcher extracts and URL-decodes it. Bing is a supplement, not a primary
source; it returns ~12 items per query.

Queries: `acquisition`, `merger`, `IPO`, `buyout`, `收购`, `并购`, `上市`.
Use short terms, not long boolean strings — Bing's RSS endpoint returns zero
entries for long queries, and adding `setmkt=zh-CN` also returns zero.

## 5. Hacker News

Algolia search:

```
https://hn.algolia.com/api/v1/search_by_date?query=<term>&tags=story
  &numericFilters=created_at_i>START,created_at_i<END&hitsPerPage=50
```

Terms: `acquisition`, `acquires`, `merger`, `IPO`, `buyout`, `goes public`,
`SPAC`, `secondary sale`.

Rules:
- Keep only titles with a deal signal.
- Skip `Ask HN` / `Show HN` unless the title contains a deal term.
- Attach `points` and `comments` to the canonical item.
- Show the HN badge only when points ≥ 10 or comments ≥ 5.
- HN is a heat signal, not a factual source.

## 6. SEC EDGAR

Full-text search:

```
https://efts.sec.gov/LATEST/search-index?q=<query>&dateRange=custom
  &startdt=YYYY-MM-DD&enddt=YYYY-MM-DD&forms=<form>
```

Queries:
- `"S-1"` with `forms=S-1` — US IPO registrations.
- `"F-1"` with `forms=F-1` — foreign private issuer IPO registrations.
- `"Item 2.01"` with `forms=8-K` — completed acquisitions/dispositions.

Requirements:
- Polite `User-Agent` with a contact email.
- Construct filing URLs from `_id` and `ciks`.
- Label as “监管文件”.
- Keep “filed” separate from “priced/completed”.

## 7. Google News site queries

Use these for startup-focused and China sources that block direct RSS:

| Query | Purpose |
|---|---|
| `site:pitchbook.com/news (acquisition OR IPO OR merger OR buyout)` | PitchBook |
| `site:news.crunchbase.com (acquisition OR IPO OR merger OR buyout)` | Crunchbase News |
| `site:strictlyvc.com (acquisition OR IPO OR merger)` | StrictlyVC |
| `site:fortune.com "Term Sheet" (acquisition OR IPO)` | Fortune Term Sheet |
| `site:axios.com "Pro Rata" (acquisition OR IPO)` | Axios Pro Rata |
| `site:theinformation.com (acquisition OR IPO OR merger)` | The Information |
| `site:dealroom.co (acquisition OR IPO OR merger)` | Dealroom |
| `site:36kr.com (收购 OR 并购 OR 上市)` | 36Kr |
| `site:caixin.com (收购 OR 并购 OR 上市)` | Caixin |
| `site:yicai.com (收购 OR 并购 OR 上市)` | Yicai |
| `site:itjuzi.com (收购 OR 并购 OR 上市)` | IT Juzi |
| `site:huxiu.com (收购 OR 并购 OR 上市)` | Huxiu |

AngelList/Wellfound are talent marketplaces, not deal-news publishers. They are
low-priority queries at best; do not treat job listings as deal news.

## 8. Negative filters

Drop items whose primary subject is:

- User acquisition, customer acquisition, talent acquisition, acquisition cost,
  acquisition fund, acquisition award, acquisition program.
- “IPO market outlook”, “IPO pipeline”, “IPO drought”, “IPO window” as generic
  analysis (unless a specific company is named).
- How-to, guide, list of, top 10, stock analysis, price target, buy/sell
  recommendations, “what is”, “explained”.
- Crypto/NFT/token speculation, real estate, mining, oil/gas, utilities, REITs.
- Generic sports/celebrity news unless it is a tech/media deal.

Chinese: 用户获取, 获客成本, 人才招聘, 购房, 房地产, 矿产, 石油, 天然气,
股市分析, 股价, 目标价, 买入评级, 什么是, 如何, 指南, 盘点, 榜单, 加密,
数字货币, NFT.

Exceptions: a genuine strategic tech deal involving a crypto/AI/energy company
may be kept after agent review.

## 9. Region keywords

**Bay Area:** San Francisco, SF, Bay Area, Silicon Valley, Palo Alto, Menlo
Park, Mountain View, Sunnyvale, Santa Clara, San Jose, Cupertino, Redwood City,
Oakland, Berkeley, Fremont, San Mateo, Foster City, Los Gatos, Santa Cruz;
旧金山, 湾区, 硅谷, 帕洛阿尔托, 山景城.

**China:** Beijing, Shanghai, Shenzhen, Hangzhou, Guangzhou, Suzhou, Nanjing,
Chengdu, Wuhan, Xi'an, Hefei, Hong Kong, Macau; 中国, 北京, 上海, 深圳, 杭州,
广州, 苏州, 南京, 成都, 武汉, 西安, 合肥, 香港, 澳门, 大中华.

**Europe:** London, Paris, Berlin, Munich, Stockholm, Amsterdam, Zurich,
Dublin, Madrid, Barcelona, Milan, Copenhagen, Oslo, Helsinki.

**US other:** New York, Boston, Seattle, Austin, Los Angeles, Chicago, Miami,
Denver, Atlanta, Dallas, Houston, Washington, Philadelphia.

**Cross-border:** both a Bay Area and a China marker appear, or the headline
explicitly says cross-border/China-US.

## 10. Sector keywords

AI/ML, SaaS/Enterprise, Fintech, Healthcare, Consumer/E-commerce,
Semiconductors/Hardware, Cybersecurity, Climate/Energy, Mobility/Transport,
Media/Gaming, Robotics/Space, Other.

See `scripts/process_deals.py` for the keyword lists. Keep them short and
specific; over-broad keywords misclassify companies.

## 11. Source tiers

- **Tier 1:** SEC/exchange filings, company press releases, Reuters, Bloomberg,
  WSJ, FT, CNBC, TechCrunch, Crunchbase News, PitchBook, The Information, 36Kr,
  Caixin, SCMP, TechNode, Pandaily.
- **Tier 2:** Axios, Fortune, CB Insights, StrictlyVC, Newcomer, Memos, Sifted,
  Tech.eu, Tech in Asia, e27, Silicon Valley Business Journal, Mercury News,
  SF Chronicle, Yicai, IT Juzi.
- **Tier 3:** Hacker News (signal only), SEO aggregators (Tracxn, Marketscreener,
  etc. — discovery only; find the original source).

Ranking boosts Tier 1 and startup-focused sources.

## 12. Health and rate limits

- Cache raw responses under `~/Desktop/ma-ipo-watch/.cache/raw/`.
- Default 8 workers; use 4 for Google/Bing if rate-limited.
- Retry twice on 429/5xx with backoff.
- Record each source's status and item count in `source_health`.
- A failed source must never block the brief; report it in “来源与方法”.
- For historical periods, weekly windows are a best effort, not an exhaustive
  archive. Say so in the methodology.
