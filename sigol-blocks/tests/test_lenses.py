import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blocks import Board                                     # noqa: E402
from lenses import gates as g                                # noqa: E402

D = dt.date(2026, 12, 7)


class T(unittest.TestCase):
    def test_의도_빠지면_거부(self):
        r = g.의도검사({"시작조건": "매일 7시", "허용행동": ["요약"]}, D)
        self.assertFalse(r["등록"])

    def test_발송엔_사람승인(self):
        c = {"시작조건": "매일", "허용행동": ["메일 발송"], "멈춤조건": "실패 3회", "만료일": "2027-01-31"}
        self.assertFalse(g.의도검사(c, D)["등록"])
        self.assertTrue(g.의도검사({**c, "사람승인": "발송 전 시골"}, D)["등록"])

    def test_블라인드_순서와_수치재현(self):
        with self.assertRaises(PermissionError):
            g.봉인판정().AI판정(1, "적합")       # 사람 봉인 전에는 못 연다
        b = g.봉인판정()
        # 73건 중 61 일치, 엇갈린 12건 중 9건 AI 정답 (지피터스 11/30)
        for i in range(73):
            b.사람판정(i, "적합")
        b.봉인하기()
        for i in range(73):
            b.AI판정(i, "적합" if i < 61 else "부적합")
            if i >= 61:
                b.정답[i] = "부적합" if i < 70 else "적합"
        r = b.결과()
        self.assertEqual(r["일치율"], 0.836)
        self.assertEqual(r["엇갈림중AI정답"], 0.75)

    def test_보류_금지(self):
        with self.assertRaises(ValueError):
            g.봉인판정().사람판정(1, "보류")

    def test_메아리_경보(self):
        self.assertTrue(g.렌즈판([("세종대왕", "비용"), ("황희", "비용")])["메아리"])
        self.assertFalse(g.렌즈판([("세종대왕", "비용"), ("허준", "아이 안전")])["메아리"])

    def test_가짜전문가_광고(self):
        self.assertEqual(g.광고검사({"품목": "건강기능식품", "추천자": "AI 약사", "AI생성": True}, D)["판정"], "BLOCK")
        self.assertEqual(g.광고검사({"품목": "화장품", "추천자": "의사", "AI생성": None}, D)["판정"], "REVIEW")
        self.assertEqual(g.광고검사({"품목": "의료기기", "추천자": "의사", "AI생성": True},
                                  dt.date(2026, 12, 8))["판정"], "PASS")    # 12/10 전

    def test_게이트는_블록이다(self):
        b = Board("게이트")
        for x in (g.intent_guard, g.persona_lens, g.ad_compliance):
            b.add(x)
        self.assertEqual(len(b.blocks), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
