import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import process_deals as p
from fetch_deals import compute_period
from labels import ANALYSIS_TAGS_MAX, build_labels, validate_labels


class TestPeriod(unittest.TestCase):
    def test_week(self):
        period = compute_period("week", date(2026, 11, 11))
        self.assertEqual(period.start.isoformat(), "2026-11-09")
        self.assertEqual(period.slug, "2026-11-09_2026-11-15")

    def test_quarter(self):
        period = compute_period("quarter", date(2026, 8, 15))
        self.assertEqual(period.start.isoformat(), "2026-07-01")
        self.assertEqual(period.end.isoformat(), "2026-09-30")
        self.assertEqual(period.slug, "2026-Q3")

    def test_complete_quarter(self):
        period = compute_period("quarter", date(2026, 11, 11), complete=True)
        self.assertEqual(period.start.isoformat(), "2026-07-01")
        self.assertEqual(period.end.isoformat(), "2026-09-30")

    def test_custom(self):
        period = compute_period("custom", date(2026, 11, 11), date(2026, 1, 1), date(2026, 3, 31))
        self.assertEqual(period.label, "2026年1月1日–3月31日")


class TestValues(unittest.TestCase):
    def test_usd(self):
        v = p.parse_value("OpenAI acquires Odessia for $300 million")
        self.assertTrue(v["disclosed"])
        self.assertEqual(v["currency"], "USD")
        self.assertEqual(v["amount"], 300_000_000)

    def test_chinese_usd_suffix(self):
        v = p.parse_value("Oura 以 6.25 亿美元收购 Counsel Health")
        self.assertTrue(v["disclosed"])
        self.assertEqual(v["currency"], "USD")
        self.assertEqual(v["amount"], 625_000_000)

    def test_chinese_yuan(self):
        v = p.parse_value("荣旗科技拟以5.62亿元收购德祺顺60%股权")
        self.assertTrue(v["disclosed"])
        self.assertEqual(v["currency"], "CNY")
        self.assertEqual(v["amount"], 562_000_000)

    def test_frequency_is_not_a_value(self):
        v = p.parse_value("SpaceX收购全美800MHz频谱申请获FCC受理")
        self.assertFalse(v["disclosed"])

    def test_revenue_is_not_a_deal_value(self):
        v = p.parse_value("Anthropic IPO定价在即：高盛预测2030年营收破6850亿美元")
        self.assertFalse(v["disclosed"])

    def test_value_text_cny(self):
        v = {"disclosed": True, "currency": "CNY", "amount": 562_000_000}
        self.assertEqual(p.value_text(v), "5.6亿元")


class TestClassification(unittest.TestCase):
    def test_ma_with_ipo_delay(self):
        self.assertEqual(p.section_of("Oura Acquires AI Startup After IPO Delay"), "ma")

    def test_ipo(self):
        self.assertEqual(p.section_of("Anthropic files for IPO seeking $88.5 billion"), "ipo")

    def test_spac_is_other(self):
        self.assertEqual(p.section_of("Korai Flix to go public via $3.5B SPAC merger"), "other")

    def test_noise(self):
        self.assertTrue(p.is_noise("User acquisition costs rise sharply"))
        self.assertTrue(p.is_noise("IPO market outlook: what to watch"))
        self.assertTrue(p.is_noise("荣旗科技拟收购德祺顺，早新闻速览"))

    def test_non_tech(self):
        self.assertTrue(p.is_non_tech("Montana PSC approves utility merger between NorthWestern and Black Hills", "utility merger"))
        self.assertTrue(p.is_non_tech("Formosa International Hotels Plans Acquisition", "hotel"))
        self.assertTrue(p.is_non_tech("GFL Environmental rejects takeover bids", "waste management"))
        self.assertFalse(p.is_non_tech("Oura to acquire AI-native Counsel Health", "health tech"))
        self.assertFalse(p.is_non_tech("Xinde Semiconductor raises $113M in IPO", "chipmaker"))

    def test_company_key_normalizes_suffix(self):
        a = p._company_key({"company": "Denglin Technology"})
        b = p._company_key({"company": "Denglin Tech"})
        self.assertEqual(a, b)


class TestCompanyExtraction(unittest.TestCase):
    def test_openai(self):
        self.assertEqual(p.extract_company_guess("OpenAI Acquires AI Travel Agent Odessia", "ma")["company"], "OpenAI")

    def test_oura(self):
        self.assertEqual(p.extract_company_guess("Oura to acquire Counsel Health for $625M", "ma")["company"], "Oura")

    def test_chinese(self):
        self.assertEqual(p.extract_company_guess("泰格医药联合Charles River私有化方达控股，目标业务初始对价4.7亿美元", "ma")["company"], "方达控股")

    def test_denglin(self):
        self.assertEqual(p.extract_company_guess("Chinese GPU maker Denglin Technology raises HK$1.41 billion in Hong Kong IPO", "ipo")["company"], "Denglin Technology")


class TestRegion(unittest.TestCase):
    def test_anthropic_is_bay_area(self):
        raw = json.loads((ROOT.parent / "evals" / "files" / "sample-raw.json").read_text())
        anthropic = next(x for x in raw["items"] if "Anthropic" in x["title"])
        item = p.make_deal_item(anthropic, 0)
        self.assertEqual(item["country"], "美国")
        self.assertEqual(item["region"], "bay_area")
        self.assertEqual(item["labels"]["region_display"], "美国 · 湾区")

    def test_nscale_is_uk(self):
        raw = {
            "title": "Nscale files for IPO", "url": "https://example.com/nscale",
            "source": "Example", "published_at": "2026-11-10T00:00:00+00:00",
            "date": "2026-11-10", "language": "en", "snippet": "AI cloud IPO",
            "raw_source": "rss", "source_tier": 2, "startup_focus": True,
        }
        item = p.make_deal_item(raw, 0)
        self.assertEqual(item["country"], "英国")
        self.assertEqual(item["labels"]["region_display"], "英国")


class TestLabels(unittest.TestCase):
    def test_cap(self):
        item = {
            "section": "ma", "subtype": "pe-buyout", "status": "announced",
            "region": "cross_border", "sector": "AI/ML",
            "value": {"disclosed": True, "usd_est": 2_000_000_000},
            "title": "AI company acquired by PE consortium in cross-border deal",
            "snippet": "antitrust review pending",
            "hn": {"points": 20, "comments": 5},
            "source_count": 3,
        }
        labels = build_labels(item)
        validate_labels(labels)
        self.assertLessEqual(len(labels["signal_tags"]), ANALYSIS_TAGS_MAX)
        self.assertEqual(labels["materiality_key"], "mega")


class TestDedup(unittest.TestCase):
    def test_fixture_duplicates(self):
        raw = json.loads((ROOT.parent / "evals" / "files" / "sample-raw.json").read_text())
        deduped = p.dedup(raw["items"])
        items = [p.make_deal_item(x, i) for i, x in enumerate(deduped)]
        merged = p.dedup_deals(items)
        openai = [x for x in merged if "odessia" in (x.get("title") or "").lower()]
        self.assertEqual(len(openai), 1)
        self.assertIn("provenance", openai[0])
        self.assertGreaterEqual(openai[0]["source_count"], 2)


if __name__ == "__main__":
    unittest.main()
