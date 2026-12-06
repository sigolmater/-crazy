import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ham import Ledger, Ship, josa, ham, 거절          # noqa: E402


class T(unittest.TestCase):
    def setUp(self):
        self.s = Ship()
        self.s.서약("김선생")
        self.n = self.s.수입올림("김선생", 1_200_000, "방과후 수강료", 증빙="12월 수강생 12명 영수증")

    def test_조사는_받침대로(self):
        self.assertEqual(ham("세종대왕", "승인", "수입 1건"), "세종대왕이 수입 1건을 승인함")
        self.assertEqual(ham("정도전", "승인"), "정도전이 승인함")
        self.assertEqual(josa("허준", "이가"), "이")
        self.assertEqual(josa("시골", "으로"), "로")

    def test_지난_운항_재현(self):
        with self.assertRaises(거절):
            self.s.승인("김선생", self.n)                 # 스스로 올린 건
        with self.assertRaises(거절):
            self.s.승인("세종대왕", self.n)               # 부서장 한도 100만
        r = self.s.승인("정도전", self.n)                 # 부함장
        self.assertEqual(r["배분"], {"운영": 720_000, "재투자": 240_000, "나눔": 120_000, "예비": 120_000})
        self.s.나눔집행("정도전", "지역아동센터", 100_000, "센터 공문 12/5")
        g = self.s.종합()
        self.assertEqual(g["위대함"], {"적립": 120_000, "집행": 100_000})
        self.assertTrue(g["종합함"]["무결"])

    def test_서약_없이는_못_탄다(self):
        with self.assertRaises(거절):
            self.s.수입올림("낯선이", 1000, "어딘가")

    def test_정지는_절대_명령(self):
        self.s.정지걸기("이순신")
        with self.assertRaises(거절):
            self.s.승인("정도전", self.n)
        with self.assertRaises(거절):
            self.s.재개("이순신")                        # 이순신은 걸 수만 있음
        self.s.재개("시골")
        self.s.승인("정도전", self.n)

    def test_출처없는_나눔은_못_보낸다(self):
        self.s.승인("정도전", self.n)
        with self.assertRaises(거절):
            self.s.나눔집행("정도전", "소문", 10_000, "")

    def test_일지를_고치면_잡히고_위치를_안다(self):
        self.s.승인("정도전", self.n)
        self.s.log.rows[2]["문장"] = "아무도 아무것도 안 함"
        g = self.s.종합()
        self.assertFalse(g["종합함"]["무결"])
        self.assertEqual(g["종합함"]["변조위치"], 2)

    def test_끝맺지_않은_문장은_기록_안됨(self):
        with self.assertRaises(ValueError):
            self.s.log.write("그냥 메모")

    def test_함을_내려도_기록은_남는다(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "일지.jsonl")
            s = Ship(ledger_path=p)
            s.서약("김선생")
            again = Ledger(p)
            self.assertEqual(len(again.rows), 2)
            self.assertTrue(again.verify()[0])

    def test_금고_원본은_해시로_찾는다(self):
        h = self.s.건[self.n]["증빙"]
        self.assertIn("영수증", self.s.vault.get(h).decode())


if __name__ == "__main__":
    unittest.main(verbosity=2)
