import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blocks import Board                                        # noqa: E402
from hangul import layers as L                                  # noqa: E402

원문 = "보일러 효율 87%, 필터 차압 초과 — 2026-12-07 밀양"


class T(unittest.TestCase):
    def test_돌아온다(self):
        for s in (원문, "", "a", "\x00\x00", "가" * 300):
            self.assertEqual(L.풀기(L.감싸기(s, "시골열쇠"), "시골열쇠").decode(), s)

    def test_전부_한글_음절(self):
        t = L.감싸기(원문, "k")
        self.assertTrue(all("가" <= ch <= "힣" for ch in t))

    def test_열쇠가_다르면_못_푼다(self):
        t = L.감싸기(원문, "맞는열쇠")
        with self.assertRaises(ValueError):
            L.풀기(t, "틀린열쇠")

    def test_한_글자만_바꿔도_잡힌다(self):
        t = L.감싸기(원문, "k")
        i = len(t) // 2
        bad = t[:i] + chr(((ord(t[i]) - 0xAC00 + 1) % 11172) + 0xAC00) + t[i + 1:]
        with self.assertRaises(ValueError):
            L.풀기(bad, "k")

    def test_같은_글_다른_열쇠는_다른_모양(self):
        self.assertNotEqual(L.감싸기(원문, "a"), L.감싸기(원문, "b"))

    def test_블록으로_꽂힌다(self):
        b = Board("한글레이어")
        b.add(L.한글감싸기)
        b.add(L.한글풀기.__class__(**{**L.한글풀기.__dict__, "gives": ("복원문",),
                                    "fn": lambda 한글문, 열쇠: {"복원문": L.풀기(한글문, 열쇠).decode()}}))
        r = b.run(원문=원문, 열쇠="k")
        self.assertEqual(r["복원문"], 원문)

    def test_초성길(self):
        표 = {"아": "기술", "설": "법무", "순": "나눔", "치": "재무", "후": "원탁"}
        self.assertEqual(L.초성길.fn(명령="세금 계산", 길표=표)["갈곳"], "재무")
        self.assertEqual(L.초성길.fn(명령="나눔 집행", 길표=표)["갈곳"], "법무")
        self.assertEqual(L.초성길.fn(명령="hello", 길표=표)["갈곳"], "원탁")


if __name__ == "__main__":
    unittest.main(verbosity=2)
