# JSON Schemas

Three files flow through the pipeline:

1. `<slug>-raw.json` — fetcher output
2. `<slug>-semi.json` — mechanical processor output, ready for enrichment
3. `<slug>-processed.json` — enriched data used by the HTML and share images

The agent edits **only the creative fields** in `semi.json` and saves it as
`processed.json`. Raw fields (`subtype`, `status`, `region`, `sector`) drive
filtering; `labels` is the display layer and must stay consistent with them.

## 1. raw.json

```json
{
  "generated_at": "2026-11-11T03:00:00+00:00",
  "period": {
    "type": "week",
    "start": "2026-11-02",
    "end": "2026-11-08",
    "label": "2026 年第 45 周（11月2日–11月8日）",
    "slug": "2026-11-02_2026-11-08",
    "anchor": "2026-11-11"
  },
  "lang": "zh",
  "jobs_count": 52,
  "source_health": [
    {"name": "TechCrunch", "type": "rss", "status": "ok", "items": 20, "errors": []}
  ],
  "items": [
    {
      "title": "...",
      "url": "...",
      "source": "TechCrunch",
      "publisher": "TechCrunch",
      "published_at": "2026-11-05T12:00:00+00:00",
      "date": "2026-11-05",
      "language": "en",
      "snippet": "...",
      "raw_source": "rss",
      "source_tier": 1,
      "startup_focus": false,
      "paywalled": false,
      "image_url": "...",
      "hn": {},
      "company_guess": ""
    }
  ]
}
```

## 2. semi.json / processed.json

```json
{
  "period": { "type": "week", "start": "...", "end": "...", "label": "...", "slug": "..." },
  "generated_at": "...",
  "lang": "zh",
  "coverage": {
    "sources_scanned": 22, "sources_ok": 19, "sources_failed": 3,
    "raw_items": 1840, "after_dedup": 620, "after_filter": 180,
    "main_cards": 47, "ledger_items": 133
  },
  "stats": {
    "core": {
      "total_deals": 180,
      "disclosed_value_usd": 48200000000,
      "disclosed_value_share": 0.62,
      "median_deal_usd": 85000000,
      "largest_deal": {"company": "...", "value_usd": 12000000000},
      "deal_size_buckets": {"lt_10m": 18, "10m_100m": 74, "100m_1b": 56, "gte_1b": 12, "undisclosed": 20}
    },
    "sections": {
      "ma": {"count": 82, "disclosed_value_usd": 30000000000, "strategic": 58, "financial": 24, "cross_border": 18, "mega_deals": 8},
      "ipo": {"count": 23, "filed": 14, "priced": 9, "debuted": 8, "withdrawn": 2, "proceeds_usd": 9200000000, "median_proceeds_usd": 420000000, "median_first_day_pop": 0.12, "exchanges": {"Nasdaq": 5}, "exchange_undisclosed": 3},
      "other": {"count": 75, "secondary-sale": 18, "pe-buyout": 22}
    },
    "regions": {"bay_area": 38, "china": 44, "us_other": 40, "europe": 22, "other": 36, "cross_border": 18},
    "sectors": {"AI/ML": 31, "Other": 63},
    "other_sector_count": 63,
    "buyers": {"strategic": 58, "pe": 24, "spac": 6, "other": 10},
    "data_quality": {"sources_ok": 19, "sources_failed": 3, "items_with_source": 180, "items_with_disclosed_value": 112, "items_with_verified_source": 176}
  },
  "comparison": null,
  "exec_summary_zh": ["..."],
  "market_watch_zh": [
    {"theme": "...", "evidence_zh": "...", "implication_zh": "...", "source_urls": ["..."]}
  ],
  "trending_sectors": [{"sector": "AI/ML", "count": 31, "value_usd": 18000000000, "takeaway_zh": "..."}],
  "active_buyers": [{"name": "...", "deals": 3, "sectors": ["AI/ML"], "value_usd": 5000000000}],
  "heat_ranking": [{"company": "...", "score": 92, "hn_points": 128, "comments": 42, "source_count": 6}],
  "what_to_watch_zh": ["..."],
  "talent_watch_zh": [{"company": "...", "signal": "hiring", "text": "...", "source_url": "..."}],
  "deal_of_period": {"company": "...", "title_zh": "...", "value_usd": 12000000000, "region": "bay_area", "summary_zh": "...", "cover_path": "..."},
  "onepager": {
    "headline_zh": "...",
    "why_zh": "一句话说明本期为什么重要",
    "kpis": [{"label": "交易数", "value": "180"}],
    "top_deal_ids": ["..."],
    "judgments_zh": ["IPO：...", "并购：...", "中国：..."],
    "insights_zh": ["...", "..."],
    "caption_zh": "...",
    "confirmed_only": true
  },
  "hr_report": {
    "headline_zh": "...",
    "pulse": {"hiring": 2, "layoff": 2, "retention": 1, "leadership": 0, "equity": 0},
    "judgment_zh": ["..."],
    "signals": [
      {
        "company": "...", "signal": "retention", "fact_zh": "...",
        "inference_zh": "...", "org_thinking_zh": "...", "action_zh": "...",
        "validation_zh": "...", "confidence": "medium", "source_url": "..."
      }
    ],
    "org_themes_zh": ["..."],
    "action_plan": [{"horizon": "0–30 天", "action": "...", "metric": "..."}],
    "due_diligence_questions": ["..."],
    "metrics": ["关键岗位空缺率", "regretted attrition"],
    "playbook": {
      "ma_100_day": [{"horizon": "Day 1", "text": "..."}],
      "ipo_readiness": ["..."],
      "distress": ["..."],
      "first_90_days": ["..."],
      "retention_tiers": [{"tier": "A 类", "text": "..."}],
      "data_checklist": ["..."],
      "roles": [{"name": "人才伙伴", "text": "..."}]
    },
    "caveat_zh": "..."
  },
  "sections": [
    {
      "id": "ma",
      "label": "并购",
      "label_en": "M&A",
      "count": 82,
      "disclosed_value_usd": 30000000000,
      "thesis_zh": "一句话结论",
      "watch_zh": ["本节关注 1", "本节关注 2"],
      "analysis_zh": [{"text": "...", "kind": "signal"}],
      "implications_zh": {"vc": ["..."], "founders": ["..."], "hr": ["..."]},
      "items": [
        {
          "id": "deal-...",
          "company": "...",
          "company_zh": "...",
          "company_desc_zh": "...",
          "title": "...",
          "title_zh": "...",
          "url": "...",
          "source": "TechCrunch",
          "sources": ["TechCrunch", "Reuters"],
          "source_tier": 1,
          "source_count": 2,
          "published_at": "2026-08-14",
          "first_seen": "2026-08-14",
          "last_seen": "2026-08-15",
          "language": "en",
          "section": "ma",
          "subtype": "strategic-acquisition",
          "status": "announced",
          "confidence": "high",
          "country": "美国",
          "region": "bay_area",
          "location": "San Francisco, CA",
          "sector": "AI/ML",
          "deal_label_zh": "OpenAI 收购 ...",
          "so_what_zh": "一句话说明为什么重要",
          "labels": {
            "subtype": "战略收购",
            "subtype_en": "strategic acquisition",
            "status": "已宣布",
            "status_en": "announced",
            "materiality": "十亿美元级",
            "materiality_key": "mega",
            "country": "美国",
            "region": "湾区",
            "region_display": "美国 · 湾区",
            "region_key": "bay_area",
            "sector": "AI/ML",
            "sector_key": "AI/ML",
            "signal_tags": ["行业整合", "AI 能力补强"],
            "people_signal": "",
            "heat": ["多源报道"]
          },
          "acquirer": "...",
          "target": "...",
          "investors": [],
          "value": {"amount": 1200000000, "currency": "USD", "usd_est": 1200000000, "disclosed": true, "qualifier": null},
          "ipo": null,
          "summary_zh": "...",
          "highlights_zh": ["...", "..."],
          "people_signal": {},
          "media": {
            "cover_path": "media/2026-Q3/covers/abc.webp",
            "cover_credit": "TechCrunch",
            "cover_source_url": "...",
            "logo_path": "media/2026-Q3/logos/abc.webp",
            "logo_domain": "openai.com",
            "logo_fallback": "O",
            "logo_color": "#1F4E79"
          },
          "provenance": [{"name": "TechCrunch", "url": "...", "tier": 1, "published_at": "..."}],
          "hn": {"points": 128, "comments": 42, "url": "..."},
          "paywalled": false,
          "startup_focus": true,
          "duplicate_candidates": [],
          "score": 42.5
        }
      ],
      "ledger": [
        {"company": "...", "deal": "...", "deal_label": "一句话交易说明", "disclosed": true, "value_usd": 120000000, "value_text": "...", "region": "china", "region_label": "中国", "sector": "Fintech", "date": "2026-08-20", "source_url": "...", "subtype": "战略收购", "status": "已宣布", "logo_fallback": "...", "logo_color": "#..."}
      ]
    }
  ],
  "sources": [{"name": "TechCrunch"}],
  "source_health": [{"name": "PitchBook", "status": "ok", "items": 12}],
  "methodology_zh": "...",
  "disclaimer_zh": "..."
}
```

## Field rules

- `period.slug` drives the output filenames: `<slug>.html`, `<slug>-summary.png`,
  `<slug>-onepager.png`, `<slug>-onepager-caption.txt`.
- `coverage` must add up: `raw_items` → `after_dedup` → `after_filter` →
  `main_cards + ledger_items`.
- `stats.core.total_deals` = `after_filter` (all filtered deals, including the
  ledger).
- `stats.core.disclosed_value_usd` sums only `value.disclosed == true`.
- `stats.sections.ipo.filed/priced/debuted/withdrawn` are separate counts.
- `labels` must match `subtype/status/region/sector`; validate before saving.
- `onepager.confirmed_only` must be `true`; the renderer must not include
  `rumored` items.
- `media.cover_path` and `media.logo_path` are relative to the output directory.
- `sources` is a list of `{name}` objects; `source_health` keeps the fetcher's
  status.

## Validation checklist

- Every item has `url` (http/https) and `source`.
- Every item has a valid `labels` object.
- No item has more than 2 `signal_tags`.
- No `rumored` item appears in the onepager.
- `stats.core.total_deals` equals the sum of section `count`.
- `main_cards + ledger_items` equals the number of filtered deals.
- Share images exist before generating the HTML if the share buttons should be
  enabled.
