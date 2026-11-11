import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from generate_html import build_leaderboards, enrich_item, render_one
from render_share_images import hr_page1_card, hr_page2_card


class TestHtml(unittest.TestCase):
    def test_render_fixture(self):
        fixture = ROOT.parent / "evals" / "files" / "sample-processed.json"
        data = json.loads(fixture.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            out = render_one(fixture, Path(tmp), no_share=True)
            html = out.read_text()
        self.assertIn("本期数据", html)
        self.assertIn("市场观察", html)
        self.assertIn("执行摘要", html)
        self.assertIn("本期 HR 判断", html)
        self.assertIn("组织思考", html)
        self.assertIn("本期十强交易", html)
        self.assertIn('data-section="ma"', html)
        self.assertIn('data-section="ipo"', html)
        self.assertIn('data-section="other"', html)
        self.assertIn('id="brief-data"', html)
        self.assertNotIn('src=""', html)
        self.assertNotIn("None", html)
        self.assertEqual(html.count('<article class="deal-card"'), sum(len(s["items"]) for s in data["sections"]))

    def test_leaderboard_disclosed_first(self):
        fixture = ROOT.parent / "evals" / "files" / "sample-processed.json"
        data = json.loads(fixture.read_text())
        sections = []
        for section in data["sections"]:
            sections.append({
                **section,
                "items": [enrich_item(x, Path("/tmp")) for x in section.get("items", [])],
            })
        disclosed, undisclosed = build_leaderboards(sections)
        self.assertEqual(disclosed[0]["company"], "Anthropic")
        disclosed_companies = {row["company"] for row in disclosed}
        self.assertFalse(disclosed_companies & {row["company"] for row in undisclosed})

    def test_hr_card_data(self):
        fixture = ROOT.parent / "evals" / "files" / "sample-processed.json"
        data = json.loads(fixture.read_text())
        page1 = hr_page1_card(data, Path("/tmp"))
        page2 = hr_page2_card(data, Path("/tmp"))
        self.assertEqual(len(page1["kpis"]), 5)
        self.assertGreaterEqual(len(page1["signals"]), 1)
        self.assertTrue(page2["ma_100_day"])
        self.assertTrue(page2["ipo_readiness"])
        self.assertTrue(page2["due_diligence"])

    def test_labels_in_fixture(self):
        fixture = ROOT.parent / "evals" / "files" / "sample-processed.json"
        data = json.loads(fixture.read_text())
        for section in data["sections"]:
            for item in section["items"]:
                labels = item.get("labels") or {}
                self.assertTrue(labels.get("subtype"))
                self.assertTrue(labels.get("status"))
                self.assertTrue(labels.get("region"))
                self.assertLessEqual(len(labels.get("signal_tags") or []), 2)


if __name__ == "__main__":
    unittest.main()
