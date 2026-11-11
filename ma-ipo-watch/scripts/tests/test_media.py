import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from company_aliases import color_for, company_hq, extract_company_guess, find_known_company, lookup_domain, monogram


class TestCompanyAliases(unittest.TestCase):
    def test_known_alias_no_network(self):
        self.assertEqual(lookup_domain("OpenAI", allow_network=False), "openai.com")
        self.assertEqual(lookup_domain("Anthropic", allow_network=False), "anthropic.com")
        self.assertEqual(lookup_domain("字节跳动", allow_network=False), "bytedance.com")

    def test_unknown_no_network(self):
        self.assertIsNone(lookup_domain("Nonexistent Company XYZ", allow_network=False))

    def test_monogram(self):
        self.assertEqual(monogram("OpenAI"), "O")
        self.assertEqual(monogram("字节跳动"), "字")
        self.assertEqual(monogram(""), "?")

    def test_color_stable(self):
        self.assertEqual(color_for("OpenAI"), color_for("OpenAI"))
        self.assertNotEqual(color_for("OpenAI"), color_for("Anthropic"))

    def test_known_company_case(self):
        self.assertEqual(find_known_company("Anthropic files for IPO"), "Anthropic")
        self.assertEqual(find_known_company("Oura to acquire Counsel Health"), "Oura")

    def test_investor_adjective_not_subject(self):
        self.assertNotEqual(find_known_company("Nvidia-backed AI cloud Nscale may push $35b IPO"), "Nvidia")

    def test_company_hq(self):
        self.assertEqual(company_hq("Anthropic"), ("美国", "bay_area"))
        self.assertEqual(company_hq("Nscale"), ("英国", "europe"))
        self.assertEqual(company_hq("Oura"), ("芬兰", "europe"))
        self.assertEqual(company_hq("Alibaba"), ("中国", "china"))

    def test_extract_oura(self):
        self.assertEqual(extract_company_guess("Oura to acquire Counsel Health for $625M", "ma")["company"], "Oura")

    def test_extract_chinese(self):
        self.assertEqual(
            extract_company_guess("泰格医药联合Charles River私有化方达控股，目标业务初始对价4.7亿美元", "ma")["company"],
            "方达控股",
        )


if __name__ == "__main__":
    unittest.main()
