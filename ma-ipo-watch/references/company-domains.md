# Company Aliases → Domains

The executable map is `scripts/company_aliases.py`. It is used only for one
thing: resolving a company name to a domain so the brief can fetch a small
favicon for the logo badge. If the domain is unknown, the brief uses a
deterministic monogram — never a guessed domain.

## How resolution works

1. **Exact alias match** — e.g. `字节跳动` → `bytedance.com`, `OpenAI` → `openai.com`.
2. **Fuzzy alias containment** — a Chinese name inside a longer headline phrase.
3. **Clearbit Autocomplete** — free, no key, works well for Latin-script names.
4. **Fallback** — first character + deterministic color.

## Coverage in the built-in map

- **China internet/platforms:** 字节跳动, 抖音, TikTok, 阿里巴巴, 淘宝, 天猫,
  蚂蚁集团, 支付宝, 腾讯, 微信, 京东, 京东物流, 拼多多, Temu, 美团, 大众点评,
  小米, 华为, 荣耀, 百度, 滴滴, 网易, 哔哩哔哩, 快手, 微博, 知乎, 小红书, 得物,
  SHEIN, 菜鸟, 顺丰, 中通, 圆通, 申通, 韵达, 极兔, 携程, 去哪儿, 唯品会, 苏宁,
  国美, 米哈游, 莉莉丝, 叠纸, 完美世界, 三七互娱, 昆仑万维, 猎豹移动, 搜狐, 新浪,
  凤凰网, 优酷, 爱奇艺, 芒果TV.
- **China AI/chips/hardware:** 商汤, 旷视, 依图, 云从, 科大讯飞, 云知声, 思必驰,
  大疆, 影石, 石头科技, 科沃斯, 追觅, 云鲸, 中芯国际, 华虹, 寒武纪, 地平线,
  黑芝麻智能, 壁仞, 沐曦, 燧原, 天数智芯, 摩尔线程, 兆芯, 龙芯, 飞腾, 海光,
  浪潮, 联想, 中兴, 烽火, 紫光, 长江存储, 长鑫存储, 华润微, 士兰微, 三安光电,
  京东方, TCL, 海信, 创维, 格力, 美的, 海尔, 九阳, 苏泊尔, 老板电器, 方太,
  安克创新.
- **China auto/mobility/energy:** 蔚来, 小鹏, 理想, 比亚迪, 吉利, 长城, 奇瑞,
  长安, 上汽, 一汽, 东风, 广汽, 北汽, 零跑, 哪吒, 极氪, 岚图, 阿维塔, 赛力斯,
  江淮, 宁德时代, 亿纬锂能, 国轩高科, 中创新航, 欣旺达, 天齐锂业, 赣锋锂业,
  华友钴业, 洛阳钼业, 紫金矿业, 中国铝业, 五矿, 宝武, 鞍钢, 河钢, 沙钢.
- **China finance/real estate/state-owned:** 平安, 陆金所, 微众银行, 众安,
  招商银行, 工商银行, 建设银行, 中国银行, 农业银行, 万科, 碧桂园, 恒大, 龙湖,
  华润, 万达, 中国移动, 中国电信, 中国联通, 国家电网, 南方电网, 中国石油,
  中国石化, 中国商飞, 中国中车.
- **US/global tech:** OpenAI, Anthropic, Google, Microsoft, Apple, Meta, Amazon,
  NVIDIA, Intel, AMD, Qualcomm, Broadcom, TSMC, Samsung, Sony, Tesla, SpaceX,
  Stripe, PayPal, Block, Coinbase, Uber, Lyft, Airbnb, DoorDash, Instacart,
  Snowflake, Databricks, Palantir, Salesforce, Oracle, SAP, Adobe, Zoom, Slack,
  Shopify, Spotify, Netflix, Disney, Comcast, Verizon, AT&T, T-Mobile.
- **Healthcare/industrial:** Pfizer, Moderna, J&J, Merck, AbbVie, Amgen, Gilead,
  Novartis, Roche, AstraZeneca, GSK, Bayer, Siemens, Bosch, Honeywell, GE, 3M,
  IBM, Dell, HP, Cisco, VMware, ServiceNow, Workday, Twilio, Okta, CrowdStrike,
  Palo Alto Networks, Fortinet, Zscaler, Cloudflare, MongoDB, Elastic, Confluent,
  HashiCorp, GitLab, GitHub, Atlassian, Figma, Canva, Notion, Airtable, Asana,
  Monday.com, Calendly, Rippling, Gusto, Deel, Remote, Brex, Ramp, Plaid, Chime,
  Robinhood, Affirm, Klarna, Revolut, Wise, Adyen, Checkout.com, Nubank, Grab,
  Gojek, Sea, Shopee, Lazada, Rakuten, Mercado Libre, Flipkart, Zomato, Swiggy,
  Ola, Paytm, PhonePe, Razorpay, CRED, Meesho, Byju's, Unacademy, Vedantu,
  Dream11, Zerodha.

## Adding a company

Add a key/value pair in `scripts/company_aliases.py`:

```python
"公司中文名": "company.com",
"English Name": "company.com",
```

Use the company's primary global domain. For Chinese companies with both a
`.com` and a `.cn`, prefer the domain used on the English site. Do not guess a
domain for an unknown company; the monogram fallback is better than a broken
logo.

## Attribution

Favicons are used for identification only. Company logos are trademarks of
their owners. The methodology note in the HTML says so.

## Headquarters mapping

`scripts/company_aliases.py` also contains `COMPANY_HQ`, which resolves a
company to `(country, region_key)`. This runs before headline text detection, so
Anthropic sourced from a Chinese outlet is still `美国 · 湾区`, not `其他`.
Keep this map updated when a company appears repeatedly in the brief.
