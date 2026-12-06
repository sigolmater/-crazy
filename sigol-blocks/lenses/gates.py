"""렌즈 게이트 네 개 — 메일에서 배운 기법을 실행 게이트로 (2026-12-03 원설계를 다시 지음).

모두 블록이다. 판에 꽂아 쓰고, 고장 나면 갈아 끼운다.
"""
import datetime as dt

from blocks import block

# ── 1. intent_guard ─────────────────────────────────────
위험행동 = ("결제", "발송", "게시", "삭제", "송금")
필수 = ("시작조건", "허용행동", "멈춤조건", "만료일")


def 의도검사(계약: dict, 오늘: dt.date | None = None) -> dict:
    오늘 = 오늘 or dt.date.today()
    빠짐 = [k for k in 필수 if not 계약.get(k)]
    문제 = [f"{k} 없음" for k in 빠짐]
    if "만료일" not in 빠짐:
        if dt.date.fromisoformat(str(계약["만료일"])) < 오늘:
            문제.append("만료일 지남")
    행동 = " ".join(계약.get("허용행동", []) if isinstance(계약.get("허용행동"), list) else [str(계약.get("허용행동", ""))])
    위험 = [w for w in 위험행동 if w in 행동]
    if 위험 and not 계약.get("사람승인"):
        문제.append(f"{','.join(위험)}에는 사람 승인 지점이 꼭 있어야 함")
    return {"등록": not 문제, "문제": 문제}


@block("의도검사", needs=("자동화계약",), gives=("등록가부",),
       check=lambda: not 의도검사({"시작조건": "x"})["등록"])
def intent_guard(자동화계약):
    """시작·허용행동·멈춤·만료일 없는 자동화는 등록 거부. 결제·발송·게시·삭제·송금은 사람 승인 필수.
    근거: 종료일 없던 수집기가 2주간 실패 문자 19통을 보낸 사례(지피터스 2026-11-16)."""
    return {"등록가부": 의도검사(자동화계약)}


# ── 2. blind_review ─────────────────────────────────────
class 봉인판정:
    """사람 판정을 먼저 봉인해야 AI 판정이 열린다. '보류'는 금지."""
    허용 = ("적합", "부적합")

    def __init__(self):
        self.사람, self.AI, self.정답 = {}, {}, {}
        self.봉인 = False

    def 사람판정(self, 건, 값):
        if self.봉인:
            raise PermissionError("이미 봉인됨")
        if 값 not in self.허용:
            raise ValueError("보류 금지: 적합/부적합 중 하나")
        self.사람[건] = 값

    def 봉인하기(self):
        self.봉인 = True

    def AI판정(self, 건, 값):
        if not self.봉인:
            raise PermissionError("사람 판정 봉인 전에는 AI 판정을 열 수 없음")
        if 값 not in self.허용:
            raise ValueError("보류 금지")
        self.AI[건] = 값

    def 결과(self) -> dict:
        공통 = [k for k in self.사람 if k in self.AI]
        일치 = sum(self.사람[k] == self.AI[k] for k in 공통)
        엇갈림 = [k for k in 공통 if self.사람[k] != self.AI[k]]
        AI맞음 = sum(1 for k in 엇갈림 if self.정답.get(k) == self.AI[k])
        return {"건수": len(공통), "일치율": round(일치 / len(공통), 3) if 공통 else None,
                "엇갈림": len(엇갈림),
                "엇갈림중AI정답": round(AI맞음 / len(엇갈림), 3) if 엇갈림 else None}


# ── 3. persona_lens ─────────────────────────────────────
@block("페르소나렌즈", needs=("렌즈메모",), gives=("렌즈결과",),
       check=lambda: 렌즈판(([("a", "x"), ("b", "x")]))["메아리"])
def persona_lens(렌즈메모):
    """페르소나는 판정 전에 '무엇을 볼지' 메모를 먼저 낸다. 모두 같은 곳만 보면 메아리 경보.
    확정은 시골 1표로만 한다. 근거: LG유플러스 연구, 관점 차이 8%p → 39%p."""
    return {"렌즈결과": 렌즈판(렌즈메모)}


def 렌즈판(메모들):
    없음 = [n for n, m in 메모들 if not str(m).strip()]
    if 없음:
        raise ValueError(f"렌즈 메모 없이 판정 불가: {없음}")
    고유 = {str(m).strip() for _, m in 메모들}
    return {"관점수": len(고유), "메아리": len(고유) == 1 and len(메모들) > 1, "확정권": "시골"}


# ── 4. ad_compliance ────────────────────────────────────
규제품목 = {
    "식품": "2026-11-27", "건강기능식품": "2026-11-27", "축산물": "2026-11-27",
    "의약품": "2026-11-27", "의약외품": "2026-11-27", "화장품": "2026-11-27",
    "의료기기": "2026-12-10",
}
전문가 = ("의사", "치과의사", "한의사", "수의사", "약사", "한약사", "대학교수")
근거 = "식약처 2026-11-26 발표, 데일리팜 https://dailypharm.com/user/news/345052"


def 광고검사(광고: dict, 오늘: dt.date | None = None) -> dict:
    오늘 = 오늘 or dt.date.today()
    품목 = 광고.get("품목", "")
    if 품목 not in 규제품목 or 오늘 < dt.date.fromisoformat(규제품목[품목]):
        return {"판정": "PASS", "근거": 근거}
    추천자 = 광고.get("추천자", "")
    전문가추천 = any(e in 추천자 for e in 전문가)
    if 전문가추천 and 광고.get("AI생성") is True:
        return {"판정": "BLOCK", "이유": f"AI로 만든 {추천자}가 {품목}을 추천", "근거": 근거}
    if 전문가추천 and 광고.get("AI생성") is None:
        return {"판정": "REVIEW", "이유": "전문가 추천인데 AI 생성 여부 미확인", "근거": 근거}
    return {"판정": "PASS", "근거": 근거}


@block("광고검사", needs=("광고",), gives=("광고판정",),
       check=lambda: 광고검사({"품목": "화장품", "추천자": "약사", "AI생성": True},
                         dt.date(2026, 12, 7))["판정"] == "BLOCK")
def ad_compliance(광고):
    """식품·의약품·화장품(11/27~)·의료기기(12/10~) 광고에 AI로 만든 전문가 추천이 있으면 차단, 불확실하면 사람 검토."""
    return {"광고판정": 광고검사(광고)}
