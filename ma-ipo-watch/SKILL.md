---
name: ma-ipo-watch
description: >
  Produces a Chinese-first, executive-ready brief of global M&A, IPO, and other
  exit/liquidity news for a chosen period (week, month, quarter, half-year, year,
  or custom range), weighted toward the Bay Area and China. The brief includes
  deal labels, statistics, market/trend analysis, cover images and company logos,
  a full deal ledger, VC/founder/HR implications, a rich Talent & Org Watch
  section, a two-page HR report for senior HRBPs and new HRDs, an HTML dashboard,
  seven 1080×1350 share cards, and a condensed WeChat Moments one-pager with
  ready-to-post caption. Use this skill whenever the user
  mentions acquisitions, M&A, mergers, IPOs, exits, liquidity events, startup
  exits, deal roundups, VC deal briefs, buyer maps, SPACs, buyouts, secondary
  sales, founder liquidity, Bay Area or China deal news, weekly/monthly/quarterly
  deal summaries, 并购与IPO观察, M&A & IPO Watch, HR 报告, HRBP/HRD talent
  briefing, or wants a shareable one-pager for 朋友圈 — even if they do not say
  “digest” or “exit.”
---

# M&A & IPO Watch (并购与IPO观察)

Build a fact-based, Chinese-language brief from public news, company
announcements, exchange filings, and SEC filings. The output is a single
self-contained HTML file plus shareable PNGs.

Default output directory: `~/Desktop/ma-ipo-watch/`.

Run the commands from this skill's directory (the directory containing this
`SKILL.md`), or pass absolute paths to the scripts. The scripts locate `assets/`
relative to themselves, so they can also be invoked from elsewhere.

## Design principles

- **Facts only.** Never invent a deal, value, investor, acquirer, layoff, or
  quote. Every card needs a source URL.
- **Chinese-first.** UI labels, summaries, analysis, and share cards are in
  Chinese. English headlines get a Chinese translation. Keep Chinese-source
  headlines as-is. `--lang en` is accepted for a future English pass, but the
  current templates remain Chinese-first.
- **Executive-first.** Prioritize what a VC/founder/HR reader can act on:
  deal type, size, region, strategic logic, valuation signal, talent impact.
- **Traceable.** Show primary and secondary sources. Label paywalled sources.
- **Transparent.** Report source health and coverage. Never claim the ledger is
  exhaustive; it is a best effort from public sources.
- **Graceful degradation.** A failed feed, missing image, or missing browser
  should never block the brief.

## Workflow

### Step 0 — Clarify period and mode

If the user did not specify a period, default to the **current calendar week**
(Mon–Sun) to date. Ask only if the request is ambiguous. Supported periods:

- `week` — Mon–Sun containing the anchor date
- `month` — calendar month
- `quarter` — calendar quarter
- `half` — H1/H2
- `year` — calendar year
- `custom` — explicit `--start/--end`

Use `--complete` for the previous complete period (e.g. last week, last quarter).
If prior processed data exists, ask whether to **rebuild** or **start fresh**:

```bash
ls -1 ~/Desktop/ma-ipo-watch/*-processed.json ~/Desktop/ma-ipo-watch/*.html 2>/dev/null
```

If the user asks to rebuild, skip to Step 5 with the existing
`*-processed.json` (or use `--rebuild-dir`). Do not fetch.

### Step 1 — Check dependencies and fetch

```bash
python3 -c "import feedparser, requests, bs4, PIL, jinja2, dateutil; print('deps OK')"
```

If anything is missing:

```bash
pip3 install -r scripts/requirements.txt
```

Run the fetcher:

```bash
python3 scripts/fetch_deals.py --period week --date 2026-11-11
```

Examples:

```bash
# Last complete quarter
python3 scripts/fetch_deals.py --period quarter --date 2026-11-11 --complete

# Custom range
python3 scripts/fetch_deals.py --start 2026-01-01 --end 2026-03-31

# Deep historical run (more query variants)
python3 scripts/fetch_deals.py --period half --date 2026-07-01 --deep

# Fast draft: skip SEC/Bing/HN, more fetch workers, no media
python3 scripts/fetch_deals.py --period week --fast
python3 scripts/process_deals.py <raw.json> -o <semi.json> --no-images --media-workers 8
```

Output: `~/Desktop/ma-ipo-watch/<slug>-raw.json`. The JSON contains `period`,
`items`, and `source_health`. Each item has `title`, `url`, `source`,
`published_at`, `language`, `snippet`, `image_url`, `source_tier`, `hn`, and
`raw_source`.

If a source fails, the fetcher logs it and continues. Report the source health
at the end.

### Step 2 — Process mechanically

```bash
python3 scripts/process_deals.py \
  ~/Desktop/ma-ipo-watch/<slug>-raw.json \
  -o ~/Desktop/ma-ipo-watch/<slug>-semi.json \
  --lang zh
```

This performs, without LLM involvement:

1. URL/title dedup and cross-language duplicate candidates
2. Noise filtering and section classification (M&A / IPO / Other)
3. Value/currency parsing, region/sector/status tagging
4. Controlled label assignment (fact labels + analysis tags)
5. Ranking, main-card caps, full ledger
6. Statistics and coverage numbers
7. Media: resolve Google News links, fetch cover images, resolve company
   domains, download logos, cache, fallback monograms

Flags: `--no-images`, `--media-workers N` (default 8), `--min-value`,
`--include-rumors`, `--scope tech|all`.

### Performance notes

- Dedup is bucket-local and should take <1s for a weekly run.
- Media is parallelized across main cards (`--media-workers`); cache reused on
  reruns. `--no-images` is the fastest draft mode.
- Share cards are rendered in parallel; use `--no-share-images` on the HTML
  generator for a draft.
- The fetcher prints fetch time; the processor prints dedup/media/total time;
  the renderer prints render time. Use these to see where time goes.

Notes:
- SEC S-1/F-1 filings are kept only when the company name signals tech,
  biotech, health, or a known company; this avoids a 100-row mining/SPAC
  ledger.
- Logos are best-effort. Ambiguous names may resolve to a different company;
  if a logo looks wrong, clear `media.logo_path` and use the monogram.
- `--no-images` produces a clean monogram-only brief and is the fastest way to
  test the pipeline.

The semi JSON is complete except for the creative fields below.

### Step 3 — Enrich (creative work)

Read the semi JSON and fill these fields. Write in Chinese.

**Per main card (`sections[*].items[*]`):**

- `title_zh` — Chinese translation of English headlines; keep Chinese titles.
- `deal_label_zh` — **one-line transaction subtitle**, e.g.
  “平头哥（T-Head）港股 IPO，募资约 30 亿美元” or
  “泰格医药/Charles River 私有化方达控股”. This is required for the
  leaderboard; never leave the reader guessing what the company actually did.
- `company_desc_zh` — one line on what the company does, if known.
- `summary_zh` — 1–2 factual sentences, 40–120 Chinese characters.
- `highlights_zh` — 2–3 bullets: valuation/consideration, strategic rationale,
  market signal, or risk. These render under “为什么重要”.
- `so_what_zh` — optional one-line “why it matters” for the card.
- `people_signal` — only if sourced: `{type: hiring|layoff|retention|leadership|equity, text, source_url}`.
- `labels.signal_tags` — review the mechanical tags; keep at most 2, only when
  the source supports them.

**Per section (`sections[*]`):**

- `thesis_zh` — one-sentence conclusion, shown as “本期判断”. Example:
  “AI/医疗补强型并购是主线，中型产业整合提供现实退出路径。”
- `analysis_zh` — 3–5 bullets, each `{text, kind}` with
  `kind = signal|driver|risk|watch`; `kind_label` renders as 趋势/驱动/风险/关注.
- `watch_zh` — 2 section-specific forward-looking bullets, used by the section
  share card.
- `implications_zh` — 2–3 bullets each for `vc`, `founders`, `hr`. If there is
  no signal, say “本期无显著信号” rather than filler.

**Per brief:**

- `exec_summary_zh` — 5 bullets: volume, biggest deal, IPO window, regional /
  cross-border flow, sector theme.
- `market_watch_zh` — 3–5 signal cards:
  `{theme, evidence_zh, implication_zh, source_urls}`. Every claim needs a
  number/company and a source.
- `trending_sectors` — top 5 with a one-line `takeaway_zh`; “其他” is shown
  separately, not in the top list.
- `active_buyers` — buyers with ≥2 deals (mechanical; review names).
- `heat_ranking` — top 5 by HN points/comments + source coverage.
- `talent_watch_zh` — 3–8 sourced people signals, or an empty list.
- `what_to_watch_zh` — 3–5 forward-looking bullets (pending deals, IPO pipeline,
  regulatory reviews).
- `deal_of_period` — the top deal with a 2-sentence thesis.
- `onepager` — 1 headline, `why_zh` (one-line “why it matters”), 4 KPI values,
  up to 5 confirmed deal IDs, `judgments_zh` (3 one-line judgments), and a
  ready-to-post Chinese caption with hashtags.
- `hr_report` — for senior HRBPs / new HRDs moving into startups or VC
  portfolio support:
  - `headline_zh`, `pulse` (hiring/layoff/retention/leadership/equity counts)
  - `judgment_zh` (3 bullets)
  - `signals` — 3–5 items, each with `fact_zh`, `inference_zh`,
    `org_thinking_zh`, `action_zh`, `validation_zh`, `confidence`, `source_url`
  - `org_themes_zh`, `action_plan` (`horizon/action/metric`),
    `due_diligence_questions`, `metrics`
  - `playbook` — `ma_100_day`, `ipo_readiness`, `distress`, `first_90_days`,
    `retention_tiers`, `data_checklist`, `roles`
  - `caveat_zh`
- `comparison` — leave `null` unless prior-period data was actually fetched.

**Region rule:** use company HQ first. Anthropic/OpenAI/Vanta are
`美国 · 湾区`; Nscale is `英国`; Oura is `芬兰`; Alibaba/平头哥/登临/芯德 are
`中国`; Labcorp is `美国 · 其他`. The processor has a `COMPANY_HQ` map; add to
it when a new company appears repeatedly.

**Verification pass:** for the top 5–10 deals, check a second source or the SEC
filing for company names, value, status, and counterparties. If sources
conflict, show the range or the most authoritative and note the conflict.

Save as `<slug>-processed.json`. Run the label validator mentally: no more than
5 fact chips, no more than 2 analysis tags, no labels outside the taxonomy.

Read `references/editorial-guide.md` for the full taxonomy, glossary, and
examples.

### Step 4 — Render share images

```bash
python3 scripts/render_share_images.py ~/Desktop/ma-ipo-watch/<slug>-processed.json
```

This writes:

- `<slug>-summary.png` — overall summary card
- `<slug>-ma.png`, `<slug>-ipo.png`, `<slug>-other.png` — section cards
- `<slug>-onepager.png` — WeChat Moments one-pager
- `<slug>-onepager-caption.txt` — ready-to-post caption
- `<slug>-hr-1.png` — HR report page 1: talent signals + org judgment
- `<slug>-hr-2.png` — HR report page 2: HRBP/HRD playbook

All cards are 1080×1350. Use `--no-standard` to render only the onepager/HR
cards, `--no-onepager` to skip the Moments card, or `--no-hr` to skip the HR
report. If Chrome/Chromium is missing, skip this step; the HTML will hide the
share buttons or offer print-to-PDF.

### Step 5 — Generate the HTML

```bash
python3 scripts/generate_html.py ~/Desktop/ma-ipo-watch/<slug>-processed.json
```

This writes `<slug>.html`, a single self-contained file with embedded images and
share PNGs. Open it:

```bash
open ~/Desktop/ma-ipo-watch/<slug>.html
```

To rebuild every brief in the directory:

```bash
python3 scripts/generate_html.py --rebuild-dir ~/Desktop/ma-ipo-watch
```

To rebuild HTML only without re-embedding share images:

```bash
python3 scripts/generate_html.py <processed.json> --no-share-images
```

### Step 6 — Report in conversation

Display a brief stats summary: total deals, disclosed value, section counts,
top region, top sector, and the share-image paths. Do not paste the whole brief.

## Batch mode (weekly / quarterly archive)

Use `scripts/batch_weeks.py` to fetch and mechanically process many periods. It
does **not** do editorial enrichment; the agent still fills summaries, deal
subtitles, section analysis, and the HR report.

```bash
# Recent weeks, skipping anything already present
python3 scripts/batch_weeks.py \
  --start 2026-09-21 --end 2026-11-15 \
  --out-dir /path/to/daily-news-digest/deals \
  --deep --skip-existing

# A quarter
python3 scripts/batch_weeks.py \
  --quarter 2026-Q3 \
  --out-dir /path/to/daily-news-digest/deals \
  --deep --skip-existing

# Draft HTML + PNGs (clearly draft quality)
python3 scripts/batch_weeks.py ... --draft --render
```

Folder layout:

```text
deals/2026/W28_20260706_20260712/
deals/2026/W39_20260921_20260927/
deals/2026/Q3_20260701_20260930/
deals/2026/index.html
```

- ISO week number (`W01–W53`) + compact start/end dates.
- `2026` is the ISO week-year, not necessarily the calendar year.
- `--skip-existing` makes the batch resumable.
- `--draft` is for previews only; replace with reviewed `processed.json` before
  sharing.
- The batch script writes `manifest.json` and year/top-level indexes.

## HTML features

- Sticky header with section nav, search, dark/light mode, print, share
- KPI strip and deal-of-the-period hero
- Executive summary
- Top 10 leaderboard with **transaction subtitles**, sorted by disclosed value
  descending; undisclosed deals are listed separately below
- **本期数据**: core stats, size buckets, M&A/IPO/other-exit splits, buyer types,
  region/sector bars, data quality, “本期之最”; “其他/未披露” are separated
  from the ranked lists
- **市场观察**: 3–5 evidence-backed signal cards, trending sectors, active
  buyers, heat ranking
- Three sections with a prominent **本期判断** thesis, 3–5 labeled analysis
  bullets, VC/founder/HR implications, cards with **为什么重要** highlights, and
  a collapsible ledger sorted disclosed-first
- Card labels: subtype, status, materiality, country/region, sector, up to 2
  analysis tags, people signal, heat
- Cover image + company logo + monogram fallback
- **人才与组织动态（HR 版）**: 5 个 talent pulse、3 条本期判断、事实/推断/
  组织思考/建议/待验证信号、组织主题、HR 行动清单、VC 投后
  due diligence 问题与跟踪指标
- **下一步关注**
- Sources, source health, methodology, label legend, disclaimer
- Share modal with seven PNG previews (including two HR pages) and caption copy
- Label filters, search, sort, ledger expansion, keyboard shortcuts

## Content quality rules

- **Never fabricate.** If a source is thin, write a shorter summary, not a
  richer one.
- **Preserve uncertainty.** “Reportedly”, “people familiar”, “up to” stay.
- **Be specific.** “Acquires X for $1.2B” beats “makes an acquisition.”
- **Attribute.** Name the source when citing a report or a person.
- **Analysis is labeled.** Market watch and implications are analysis, not fact.
- **No sentiment scores.** No “market temperature”, no positive/negative tags.
- **No unsupported trends.** Do not say “up 20%” without prior-period data.
- **No inferred layoffs.** People signals require explicit sourcing.
- **Disclosed only.** Totals say “仅统计已披露金额”; undisclosed values are
  “未披露”.

## Output files

```
~/Desktop/ma-ipo-watch/
├── <slug>-raw.json
├── <slug>-semi.json
├── <slug>-processed.json
├── <slug>.html
├── <slug>-summary.png
├── <slug>-ma.png
├── <slug>-ipo.png
├── <slug>-other.png
├── <slug>-onepager.png
├── <slug>-onepager-caption.txt
├── <slug>-hr-1.png
├── <slug>-hr-2.png
├── media/<slug>/covers/
├── media/<slug>/logos/
└── .cache/
```

For the `daily-news-digest` archive, write the package to
`/home/berkelium/source_code/daily-news-digest/deals/<YYYY>/<MM>/` by passing
`--out-dir` to the processor and generator:

```bash
python3 scripts/process_deals.py raw.json -o <archive>/<slug>-semi.json --out-dir <archive>
python3 scripts/render_share_images.py <archive>/<slug>-processed.json
python3 scripts/generate_html.py <archive>/<slug>-processed.json
```

## References

- `references/sources.md` — feeds, query matrix, site queries, tiers, negative
  filters, region/sector keywords.
- `references/editorial-guide.md` — taxonomy, labels, analysis frameworks,
  Chinese glossary, statistics and market-watch rules, onepager rules.
- `references/company-domains.md` — Chinese company aliases and logo fallback.
- `references/schemas.md` — raw/semi/processed JSON schemas and validation
  checklist.

## Cron / scheduling

Do not set up cron or launchd unless the user explicitly asks. If they do, the
cron job should only run `fetch_deals.py`; the agent still does the enrichment
and generation interactively.
