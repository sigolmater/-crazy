import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blocks import Board                                   # noqa: E402
from going_way import engine as g                          # noqa: E402
from ham.ledger import Ledger                              # noqa: E402
from ham.seal import ham                                   # noqa: E402

# 좌표는 시험용 값(실측 아님): 같은 위도 위의 세 점
A, B = (35.40, 128.80), (35.40, 128.90)
요청 = {"출발": "거점 가", "도착": "현장 나", "들름": "들름 다", "출발좌표": A, "도착좌표": B,
       "들름좌표": (35.401, 128.85), "우회한도km": 2.0}


def 판():
    b = Board("고잉웨이")
    for x in (g.한글구조화, g.골든존판정, g.고잉웨이처리):
        b.add(x)
    return b


class T(unittest.TestCase):
    def test_골든존이면_정산대기까지(self):
        r = 판().run(요청=요청)
        s = r["로그열"]
        self.assertEqual(s[0]["state_transition"], {"before": "IDLE_VECTOR", "after": "VALIDATED_CANDIDATE"})
        self.assertEqual(s[1]["state_transition"]["after"], "DEAL_LOCKED_AND_SETTLEMENT_QUEUED")
        self.assertTrue(s[1]["value_and_settlement"]["human_approval_required_for_final_payout"])
        self.assertIsNone(s[1]["value_and_settlement"]["golden_bonus_won"])

    def test_멀리_돌면_거절(self):
        r = 판().run(요청={**요청, "들름좌표": (35.50, 128.85)})     # 약 11km 북쪽
        self.assertEqual(r["로그열"][-1]["state_transition"]["after"], "REJECTED")
        self.assertGreater(r["판정"]["detour_km"], 2.0)

    def test_빠진_항목은_받지_않음(self):
        with self.assertRaises(Exception):
            판().run(요청={**요청, "들름좌표": None})

    def test_사람_승인_없이_지급_없음(self):
        s = 판().run(요청=요청)["로그열"]
        with self.assertRaises(PermissionError):
            g.지급승인(s, "")
        self.assertEqual(g.지급승인(s, "시골")[-1]["state_transition"]["after"], "PAID")

    def test_건너뛰는_전이는_막힘(self):
        with self.assertRaises(ValueError):
            g.전이("IDLE_VECTOR", "PAID")

    def test_거리_계산(self):
        self.assertAlmostEqual(g.km((0, 0), (0, 1)), 111.195, places=2)

    def test_일지에_봉인(self):
        s = 판().run(요청=요청)["로그열"]
        L = Ledger()
        for r in s:
            L.write(ham("고잉웨이", "기록", f"{r['sequence_no']}번 {r['state_transition']['after']} 전이"), **r)
        self.assertTrue(L.verify()[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
