import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from blocks import Board, BoardError, block, build          # noqa: E402
from examples import good_wealth as gw                        # noqa: E402

PLAN = os.path.join(ROOT, "plans", "good_wealth.json")
후보 = [
    {"이름": "산불 이재민", "긴급도": 5, "필요액": 80_000, "출처": "시험용"},
    {"이름": "지역아동센터", "긴급도": 3, "필요액": 200_000, "출처": "시험용"},
    {"이름": "독거어르신 난방", "긴급도": 4, "필요액": 50_000, "출처": "시험용"},
]
입력 = dict(수입={"금액": 1_200_000, "출처": "방과후 수강료"}, 비율=gw.초안비율, 후보=후보)


class T(unittest.TestCase):
    def test_순서는_판이_정한다(self):
        b = build(PLAN)       # 설계도에 거꾸로 적어도
        self.assertEqual(b.order(입력.keys()), ["출처확인", "언약배분", "긴급나눔", "봉인"])

    def test_1원도_새지_않는다(self):
        r = build(PLAN).run(**입력)
        self.assertEqual(sum(r["배분"].values()), 1_200_000)
        self.assertEqual(sum(r["나눔집행"].values()) + r["나눔잔액"], r["배분"]["나눔"])

    def test_긴급할수록_더_받고_필요액은_넘지_않는다(self):
        r = build(PLAN).run(**입력)
        n = r["나눔집행"]
        self.assertGreater(n["산불 이재민"], 0)
        for c in 후보:
            self.assertLessEqual(n.get(c["이름"], 0), c["필요액"])
        self.assertGreaterEqual(n["산불 이재민"] / 5, n["지역아동센터"] / 3 - 1)

    def test_출처없는_돈은_거절(self):
        with self.assertRaises(BoardError):
            build(PLAN).run(**{**입력, "수입": {"금액": 5000, "출처": ""}})

    def test_규격이_다르면_못_끼운다(self):
        b = build(PLAN)

        @block("엉뚱", needs=("금액",), gives=("나눔집행",))
        def 엉뚱(금액):
            return {"나눔집행": {}}
        with self.assertRaises(BoardError):
            b.swap("긴급나눔", 엉뚱)

    def test_터지면_예비로_스스로_갈아끼운다(self):
        b = build(PLAN)

        @block("긴급나눔", needs=("배분", "후보"), gives=("나눔집행", "나눔잔액"), version="고장")
        def 고장(배분, 후보):
            """시험용 고장 부품. 항상 터진다."""
            raise RuntimeError("부품 고장")
        b.swap("긴급나눔", 고장)          # 고장 난 부품을 일부러 끼움
        r = b.run(**입력)                  # 그래도 판은 돈다
        self.assertNotEqual(b.blocks["긴급나눔"].version, "고장")
        self.assertEqual(sum(r["나눔집행"].values()) + r["나눔잔액"], r["배분"]["나눔"])
        self.assertTrue(any(x["act"] == "터짐" for x in b.log))

    def test_기록을_고치면_잡힌다(self):
        b = build(PLAN)
        b.run(**입력)
        self.assertTrue(b.verify())
        b.log[1]["block"] = "가짜"
        self.assertFalse(b.verify())

    def test_비율은_코드가_아니라_값이다(self):
        r = build(PLAN).run(**{**입력, "비율": {"운영": 50, "재투자": 20, "나눔": 20, "예비": 10}})
        self.assertEqual(r["배분"]["나눔"], 240_000)

    def test_출처없는_긴급도는_사실이_아니다(self):
        r = build(PLAN).run(**{**입력, "후보": 후보 + [{"이름": "소문", "긴급도": 5, "필요액": 99_999}]})
        self.assertNotIn("소문", r["나눔집행"])

    def test_의견은_가중확률로_낸다(self):
        from examples.opinion import 가중의견
        b = Board("의견")
        b.add(가중의견)
        r = b.run(의견들=[{"주체": "이순신", "확률": 0.9, "가중치": 2, "표본": 10},
                         {"주체": "황희", "확률": 0.5, "가중치": 1, "표본": 10}])
        self.assertAlmostEqual(r["의견확률"], 0.767, places=3)
        self.assertGreater(r["의견폭"], 0)

    def test_해례_없는_블록은_안_받는다(self):
        @block("무해례", needs=("a",), gives=("b",))
        def 무해례(a):
            return {"b": a}
        with self.assertRaises(BoardError):
            Board().add(무해례)

    def test_천지인_세_값(self):
        from blocks import judge
        self.assertEqual(judge.사실("x", "", True)["값"], 0)        # 출처 없으면 보류
        self.assertEqual(judge.사실("x", "공문", True)["값"], 1)
        self.assertEqual(judge.의견(0.77, 0.1)["값"], 1)
        self.assertEqual(judge.의견(0.55, 0.1)["값"], 0)            # 걸치면 보류

    def test_한_홈에_한_주인(self):
        b = Board()
        b.add(gw.출처확인)
        with self.assertRaises(BoardError):
            b.add(block("또출처", needs=("x",), gives=("금액",))(lambda x: {"금액": 1}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
