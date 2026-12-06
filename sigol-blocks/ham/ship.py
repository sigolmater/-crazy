"""함(艦) — 언약에 서약한 자만 타는 배. 수입은 블록 판(선한 수익화)으로 나눈다.

언약 다섯 조항과 배분 비율은 초안이며 시골 승인 전이다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from blocks import build                                   # noqa: E402
from examples import good_wealth as gw                     # noqa: E402

from . import crew                                         # noqa: E402
from .ledger import Ledger, Vault                          # noqa: E402
from .seal import ham, won                                 # noqa: E402

PLAN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plans", "good_wealth.json")

언약초안 = [
    "선은 올바른 시작이다: 모든 수입은 출처를 밝힌다",
    "끝맺지 않은 일은 없는 일이다: 모든 행위는 '~함'으로 봉인한다",
    "스스로 올린 건을 스스로 승인하지 않는다",
    "거둔 것은 나눈다: 운영 60, 재투자 20, 나눔 10, 예비 10",
    "정지는 절대 명령이다",
]


class 거절(Exception):
    pass


class Ship:
    def __init__(self, 이름="시골함", ledger_path=None, 비율=None):
        self.이름 = 이름
        self.언약 = list(언약초안)
        self.비율 = dict(비율 or gw.초안비율)
        self.승조원 = crew.roster()
        self.멤버 = {}                 # 이름 → 서약 여부
        self.log = Ledger(ledger_path)
        self.vault = Vault()
        self.금고 = {k: 0 for k in self.비율}
        self.건 = {}                   # 번호 → {올린이, 금액, 출처, 상태}
        self.정지 = False
        self.나눔누계 = {"적립": 0, "집행": 0}
        self.log.write(ham(self.이름, "출항"), 언약=self.언약, 비율=self.비율)

    # ── 승선 ────────────────────────────────────────
    def 서약(self, 이름: str, 동의: bool = True):
        if not 동의:
            raise 거절(f"{이름}: 언약에 서약하지 않으면 탈 수 없음")
        self.멤버[이름] = True
        self.log.write(ham(이름, "언약에 서약하고 승선"))

    def _신원(self, 이름):
        if 이름 in self.승조원:
            return self.승조원[이름]["계급"]
        if self.멤버.get(이름):
            return "멤버"
        raise 거절(f"{이름}: 승선하지 않은 자")

    def _정지확인(self):
        if self.정지:
            raise 거절("정지 중: 모든 명령이 멈춤")

    # ── 수입 ────────────────────────────────────────
    def 수입올림(self, 올린이, 금액, 출처, 증빙: str | None = None) -> int:
        self._정지확인()
        self._신원(올린이)
        n = len(self.건) + 1
        h = self.vault.put(증빙) if 증빙 else None
        self.건[n] = {"올린이": 올린이, "금액": int(금액), "출처": 출처, "상태": "대기", "증빙": h}
        self.log.write(ham(올린이, "올림", f"수입 {won(int(금액))}", f"{출처}에서 받은"), 건=n, 증빙=h)
        return n

    def 승인(self, 승인자, n, 후보=()) -> dict:
        self._정지확인()
        계급 = self._신원(승인자)
        건 = self.건[n]
        if 건["상태"] != "대기":
            raise 거절(f"{n}번은 이미 {건['상태']}")
        if 승인자 == 건["올린이"]:
            self.log.write(ham(승인자, "거절당", "자기 건 승인", "언약 3조로"), 건=n)
            raise 거절("스스로 올린 건은 스스로 승인할 수 없음")
        if 건["금액"] > crew.한도[계급]:
            self.log.write(ham(승인자, "거절당", "승인", f"{계급} 한도 {won(int(crew.한도[계급]))} 초과로"), 건=n)
            raise 거절(f"{계급} 한도 초과")
        board = build(PLAN)
        r = board.run(수입={"금액": 건["금액"], "출처": 건["출처"]}, 비율=self.비율, 후보=list(후보))
        for k, v in r["배분"].items():
            self.금고[k] += v
        self.나눔누계["적립"] += r["배분"]["나눔"]
        건["상태"] = "승인"
        self.log.write(ham(승인자, "승인·배분", f"{n}번 수입 {won(건['금액'])}"), 건=n, 배분=r["배분"])
        return r

    def 나눔집행(self, 집행자, 대상, 금액, 출처):
        """나눔 금고에서 실제로 내보낸다. 대상의 긴급함은 출처가 있어야 한다."""
        self._정지확인()
        계급 = self._신원(집행자)
        if not str(출처).strip():
            raise 거절("출처 없는 나눔 대상은 사실이 아님")
        if 금액 > crew.한도[계급]:
            raise 거절(f"{계급} 한도 초과")
        if 금액 > self.금고["나눔"]:
            raise 거절("나눔 금고 잔액 부족")
        self.금고["나눔"] -= 금액
        self.나눔누계["집행"] += 금액
        self.log.write(ham(집행자, "보냄", won(금액), f"{대상}에"), 출처=출처)

    # ── 정지 ────────────────────────────────────────
    def 정지걸기(self, 누가):
        if 누가 not in crew.정지권:
            raise 거절(f"{누가}: 정지권 없음")
        self.정지 = True
        self.log.write(ham(누가, "정지를 검", None))

    def 재개(self, 누가):
        if 누가 not in crew.재개권:
            raise 거절(f"{누가}: 재개권 없음")
        self.정지 = False
        self.log.write(ham(누가, "재개"))

    # ── 종합 ────────────────────────────────────────
    def 종합(self) -> dict:
        ok, at = self.log.verify()
        return {
            "거대함": {"총수입": sum(b["금액"] for b in self.건.values() if b["상태"] == "승인"),
                     "승선": len(self.승조원) + len(self.멤버)},
            "위대함": dict(self.나눔누계),
            "종합함": {"금고": dict(self.금고), "일지": len(self.log.rows), "무결": ok, "변조위치": at},
        }
