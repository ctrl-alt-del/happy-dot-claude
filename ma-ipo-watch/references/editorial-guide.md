# Editorial Guide

How to turn fetched deal news into a concise, trustworthy Chinese brief for VC
executives, founders, and HR/talent leaders.

## Contents

1. Audience and tone
2. Section and subtype taxonomy
3. Label taxonomy
4. Fact rules
5. Writing summaries and highlights
6. Section analysis
7. VC / founder / HR implications
8. Statistics rules
9. Market watch rules
10. Talent & Org Watch rules
11. WeChat Moments one-pager
12. Chinese glossary and formatting

## 1. Audience and tone

The reader is a busy Chinese-speaking VC partner, founder, or HR executive. They
scan for:

- What happened (company, deal type, amount, region)
- Why it matters (strategic logic, valuation signal, market pattern)
- What to do next (comparable exits, buyer map, talent implications)

Tone: concise, factual, executive-level. No hype, no clickbait, no generic
“AI is hot” commentary. Prefer concrete numbers and company names over
adjectives. Use “据…报道”, “公司公告”, or “分析” to distinguish evidence from
interpretation.

## 2. Section and subtype taxonomy

### Sections

- `ma` — 并购 M&A
- `ipo` — IPO
- `other` — 其他退出 Other Exits

### Subtypes

| Subtype | Chinese | Use when |
|---|---|---|
| strategic-acquisition | 战略收购 | A strategic buyer acquires a company |
| merger-of-equals | 对等合并 | Two companies merge as equals |
| stake-acquisition | 股权收购 | A minority/majority stake, not full control |
| carve-out | 分拆剥离 | A unit is separated or divested |
| asset-sale | 资产出售 | Assets, not the whole company |
| acqui-hire | 人才收购 | The deal is primarily about the team |
| pe-buyout | PE 收购 | Sponsor/PE-led buyout |
| mbo | 管理层收购 | Management buys the company |
| secondary-sale | 老股转让 | Founder/employee secondary liquidity |
| tender-offer | 要约收购 | Tender offer for shares |
| spac-merger | SPAC 合并 | De-SPAC / SPAC merger |
| reverse-merger | 借壳上市 | Reverse merger into a listed shell |
| direct-listing | 直接上市 | Direct listing (IPO section) |
| ipo-filing | IPO 申报 | S-1/F-1/A-1 filing, 递表 |
| ipo-priced | IPO 定价 | Offer price set |
| ipo-debut | IPO 首日 | First day of trading |
| ipo-withdrawn | 撤回 IPO | Withdrawn/postponed IPO |
| shutdown | 关停 | Orderly shutdown |
| liquidation | 清算 | Liquidation/insolvency |
| restructuring | 破产重整 | Bankruptcy/reorganization |
| other | 其他 | Anything that does not fit |

### Status

`rumored` 传闻, `reported` 据报, `announced` 已宣布, `pending-regulatory` 待监管,
`completed` 已完成, `terminated` 已终止, `filed` 已申报, `priced` 已定价,
`debuted` 已上市, `withdrawn` 已撤回.

Default to confirmed/announced. Rumors require `--include-rumors` and must be
labeled. A status update (rumor → announced → completed) should merge into one
item with a timeline, not create duplicate cards.

## 3. Label taxonomy

### Fact labels (max 5 chips per card)

- **Subtype** — see table above.
- **Status** — see list above.
- **Materiality** — 十亿美元级 (≥$1B), 重大交易 (≥$100M), 中型交易
  ($10M–$100M), 未披露/小额 (<$10M or undisclosed).
- **Region** — 湾区, 中国, 跨境, 美国 · 其他, 欧洲, 其他.
- **Sector** — AI/ML, SaaS/企业服务, 金融科技, 医疗健康/生物科技, 消费/电商,
  半导体/硬件, 网络安全, 气候/能源, 出行/交通, 媒体/游戏, 机器人/航天, 其他.

### Analysis tags (max 2 per card, labeled “解读”)

`行业整合`, `跨界扩张`, `AI 能力补强`, `人才争夺`, `估值信号`, `监管风险`,
`困境出售`, `市场进入`, `纵向整合`, `资本回收`.

Use an analysis tag only when the source supports it. Examples:

- “行业整合” — a large incumbent buys a direct competitor, or several deals in
  the same sector close in one period.
- “AI 能力补强” — the target’s AI/ML capability is explicitly the rationale.
- “监管风险” — antitrust/CFIUS/SAMR review is mentioned.
- “困境出售” — distressed sale, bankruptcy, or fire sale.
- “资本回收” — PE/MBO or a sponsor exiting an investment.

### Heat signals

`本期焦点`, `多源报道` (≥3 sources), `HN 热议` (points ≥10 or comments ≥5).

### Rules

- Never invent a label; omit unknown dimensions.
- Keep fact labels and analysis tags visually distinct.
- No sentiment labels (“利好/利空”), no audience tags on every item, no
  “market temperature” label.
- The ledger shows subtype, deal label, region, and status.

### 3.1 Region and country

Always resolve a company's HQ before using headline text. Store `country` and
`region` separately, and display `region_display`:

- Anthropic / OpenAI / Vanta → 美国 · 湾区
- Nscale → 英国
- Oura → 芬兰
- Alibaba / 平头哥 / 登临 / 芯德 → 中国
- Labcorp → 美国 · 其他
- Big Caring → 马来西亚
- Windward → 瑞士
- AgomAb → 比利时
- DoubleU Games → 韩国

Fallback order: company HQ → explicit country/city in the headline → source
locale → 其他. A Chinese-language source does not automatically mean the
company is Chinese; Anthropic from 36氪 is still 美国 · 湾区.

### 3.2 Deal subtitle

Every main card and leaderboard row needs `deal_label_zh` — one line that says
what actually happened:

- Alibaba → “平头哥（T-Head）港股 IPO，募资约 30 亿美元”
- Anthropic → “Anthropic 美股 IPO，拟募资 88.5 亿美元”
- 方达控股 → “泰格医药/Charles River 私有化方达控股”
- Oura → “Oura 收购 AI 医疗公司 Counsel Health”

Do not show only the parent company when the transaction is about a subsidiary,
asset, or listed unit.

## 4. Fact rules

- Never invent a deal, value, investor, acquirer, layoff, or quote.
- Preserve uncertainty: “reportedly”, “people familiar”, “up to”, “据报”.
- If sources conflict, show the range or the most authoritative source and note
  the conflict.
- Do not infer a deal value from a valuation or market cap.
- Do not infer layoffs or hiring from an acquisition. Only include a people
  signal when the source explicitly says so.
- Every card needs at least one source URL.
- Analysis is explicitly labeled “分析” and tied to the facts.
- If a section has no significant signal, say so; do not fill space.

## 5. Writing summaries and highlights

For each main card:

- `deal_label_zh`: one-line transaction subtitle. This is the line that makes
  the leaderboard readable; never omit it for a top deal.
- `summary_zh`: 1–2 sentences, 40–120 Chinese characters. What happened, who is
  involved, amount/status if known. No hype.
- `highlights_zh`: 2–3 bullets. Each bullet adds a distinct angle:
  - Valuation/consideration (“全现金”, “股票交易”, “溢价 35%”)
  - Strategic rationale (“补强 AI 基础设施”, “进入东南亚市场”)
  - Market signal (“本月第 3 笔 AI 基础设施并购”)
  - Risk (“待反垄断审批”)
- `company_desc_zh`: one line on what the company does, if known.
- `title_zh`: translate English headlines; keep Chinese headlines as-is.

Avoid repeating the headline in the summary. The summary should answer “so
what” in one breath.

## 6. Section analysis

Start each section with `thesis_zh` — one sentence that states the conclusion.
Then add 3–5 bullets, each labeled:

- `signal` / 趋势 — a pattern across deals (“AI 基础设施占并购金额的 40%”)
- `driver` / 驱动 — why it is happening (“IPO 窗口选择性开放，PE 转向并购”)
- `risk` / 风险 — what could go wrong (“3 笔交易待反垄断审批”)
- `watch` / 关注 — what to watch next (“2 家 AI 公司已递交 S-1”)

The UI renders the thesis as “本期判断” and the bullets with bold labels, so an
executive can read the section conclusion without scanning every card.

Do not write generic commentary. If the data does not support a pattern, say
“本期样本有限” and keep the bullet factual.

## 7. VC / founder / HR implications

### VC

- Sector momentum: which sectors are consolidating, which are quiet.
- Exit routes: M&A vs IPO vs secondary; who is buying.
- Valuation marks: disclosed multiples, premiums, down/up rounds (only if
  sourced).
- Liquidity: secondary/tender activity, PE take-privates.

### Founders

- Comparable exits: who bought whom, at what size.
- Buyer map: strategic vs PE vs SPAC; repeat buyers.
- Timing: IPO window, pending deals, regulatory risk.
- Deal structure: cash vs stock, earn-outs, retention packages (if disclosed).

### HR

- Hiring/layoff signals: post-merger integration, IPO hiring, restructuring.
- Retention risk: key-team deals, acqui-hires, retention packages.
- Leadership changes: CEO/CFO/CHRO moves around exits.
- Equity liquidity: secondary sales, tender offers, lockup expiries.

Keep each audience to 2–3 bullets. If no signal, say “本期无显著信号” rather
than filler.

## 8. Statistics rules

- Count only disclosed values in totals; show “仅统计已披露金额” and the
  disclosed-value share.
- Never count the same deal twice. One item per deal, one latest status.
- IPO filings and priced IPOs are separate counts. Do not add IPO valuation to
  M&A deal value; keep `amount_raised`, `valuation`, and `deal value` separate.
- Show median only when n ≥ 5; otherwise show the count and omit the median.
- Size buckets: <$10M, $10M–$100M, $100M–$1B, ≥$1B, 未披露.
- Buyer type: 战略买方, PE/财务买方, SPAC, 其他.
- Rank all leaderboards/ledgers by disclosed value descending. Put “未披露”
  in a separate list/section, never mixed into the ranked list.
- Exclude “其他” from the top sector/region lists; show it as a separate muted
  line. The same applies to “交易所未披露”.
- Region and sector splits use counts and disclosed value.
- Data quality: sources ok/failed, items with source, items with disclosed
  value, verified-source share.
- `comparison` is null unless prior-period data was actually fetched and cached.
  Never imply a trend from one period.

## 9. Market watch rules

- 3–5 bullets. Each has: theme, evidence (numbers/companies), implication, and
  source URL(s).
- Every claim must be traceable to the data or a linked source. Label the
  section “分析”.
- 热门行业: top 5 by count/value, with a one-line takeaway based on actual deals.
- 活跃买家: only buyers with ≥2 deals in the period.
- 热度榜: rank by HN points/comments + source coverage; label “社区热度”, not
  “市场情绪”.
- If the sample is thin (<10 deals), state “样本有限，趋势判断谨慎” and avoid
  strong conclusions.
- Do not use a “market temperature” score, sentiment gauge, or generic “AI is
  hot” commentary.

## 10. Talent & Org Watch rules (HR edition)

Audience: senior HRBPs and new HRDs preparing to move into startups or VC
post-investment / portfolio HR. The report should help them diagnose the
talent and organization implications of deals, not just list hiring/layoff
headlines.

### Signal rules

Only include sourced facts:

- **Hiring** — explicit hiring plans or “adds N jobs”.
- **Layoff** — explicit layoffs, redundancies, or job cuts.
- **Retention** — retention packages, key-team retention.
- **Leadership** — CEO/CFO/CHRO appointments or departures.
- **Equity** — secondary/tender offers, lockup expiries, equity incentives.

Never infer headcount, layoffs, or compensation figures. If none, write
“本期无重大人才信号”.

### Rich report structure

For each of 3–5 signals:

- `fact_zh` — sourced fact.
- `inference_zh` — explicit inference (start with “推断” or “可能”), with
  reasoning. Example: “硬件公司进入临床服务，可能缺少临床运营、合规与支付方
  关系人才。”
- `org_thinking_zh` — organization design questions: reporting lines, decision
  rights, culture, spans/layers, integration model.
- `action_zh` — 0–90 day HR action: retention packages, integration office,
  compensation benchmarking, communication cadence.
- `validation_zh` — what internal data would confirm or change the inference.
- `confidence` — high / medium / low.
- `source_url`.

Also produce:

- `pulse` — counts for hiring / layoff / retention / leadership / equity.
- `judgment_zh` — 3 conclusions for the period.
- `org_themes_zh` — 3 cross-deal organization themes.
- `action_plan` — 0–30 / 30–90 / 90–180 day actions with metrics.
- `due_diligence_questions` — 5 VC post-investment talent questions.
- `metrics` — 5 HR metrics to track.
- `playbook` — M&A 100-day plan, IPO readiness, distress/redeployment,
  first 90 days.
- `caveat_zh` — public-information caveat.

### Frameworks to use

- **M&A 100 days**: Day 1, 30/60/90, 6–12 months; retention segmentation
  (A/B/C), overlap analysis, decision rights, culture integration.
- **IPO readiness**: equity/lockup, comp committee/disclosure, leadership
  bench, public-company compliance, employer brand, HR data.
- **Distress**: severance/works council compliance, outplacement,
  redeployment, knowledge transfer, employer brand.
- **VC post-investment**: talent due diligence, org health, key-person risk,
  comp bands, hiring plan, leadership assessment.

Do not write generic HR commentary. Every inference needs a “because” and a
“what would change our mind”.

## 11. WeChat Moments one-pager

- 1 headline (max 2 lines), `why_zh` (one-line “why it matters”), 4 KPIs,
  up to 5 confirmed/announced deals **with deal subtitles**.
- 3 “本期判断” bullets (`judgments_zh`): IPO / 并购 / 中国, each one line.
- A “交易结构” strip: 并购 / IPO / 其他退出 / 披露率.
- 3 热门行业 chips, 2 “本期关注” bullets.
- Confirmed/announced only; no rumors.
- Logos/monograms only; no publisher photos.
- Label “本期精选” so it does not imply completeness.
- If fewer than 5 deals, show 3–4 and “本期交易较少”; never pad.
- Caption: 2–3 sentences + hashtags (#并购 #IPO #VC #创业 #湾区 #中国).
- The caption can say the full brief is available on request.
- Mobile readability: large type, high contrast, flat colors. If content
  overflows 1080×1350, drop the 5th deal rather than shrinking fonts.

## 12. Chinese glossary and formatting

| English | Chinese |
|---|---|
| M&A | 并购 |
| acquisition | 收购 |
| merger | 合并 |
| merger of equals | 对等合并 |
| tender offer | 要约收购 |
| take-private | 私有化 |
| management buyout (MBO) | 管理层收购 |
| leveraged buyout (LBO) | 杠杆收购 |
| carve-out | 分拆 |
| divestiture | 剥离 |
| stake acquisition | 股权收购 |
| secondary sale | 老股转让 |
| IPO | 首次公开募股（IPO） |
| filing / S-1 | 递交招股书 / 申报 |
| pricing | 定价 |
| debut | 上市首日 |
| direct listing | 直接上市 |
| SPAC | 特殊目的收购公司（SPAC） |
| reverse merger | 借壳上市 |
| asset sale | 资产出售 |
| acqui-hire | 人才收购 |
| shutdown | 关停 |
| liquidation | 清算 |
| restructuring | 破产重整 |
| layoffs | 裁员 |
| retention | 人才保留 |
| equity incentive | 股权激励 |
| lockup expiry | 限售股解禁 |
| valuation | 估值 |
| amount raised | 融资额 |
| deal value | 交易金额 |
| undisclosed | 未披露 |
| Bay Area | 湾区 / 旧金山湾区 |
| cross-border | 跨境 |

Formatting:

- Amounts: `12亿美元`, `86亿元人民币`, `3.5亿欧元`; use `约` for approximations;
  keep the original currency and add USD estimates only in aggregates.
- Percentages: `上涨 12%`, `溢价 35%`.
- Dates: `2026年11月5日`; periods: `2026年第三季度`.
- Lists: 2–3 bullets per card; 3–5 per section analysis; no paragraph walls.
- Avoid translating “exit” literally in every sentence; use “退出” for the
  concept, “退出方式” for the category.
