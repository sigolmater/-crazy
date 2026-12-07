"""고잉웨이 메인 엔진 (GW-MAIN-CORE) — '어차피 가는 길' 매칭을 블록 판으로.

흐름: 한글구조화 → 골든존판정 → 상태전이 → 정산대기 → 봉인(함 일지)
붙여 받은 로그 스키마(event/state/governance/value/next_actions)를 그대로 따르되, 정의가 없는 값은 지어 넣지 않는다:
  - 골든 보너스 금액, 회수·재투자 비율: 시골 확정 전이라 None (초안)
  - 최종 지급은 언제나 사람 승인 필요
골든존 정의: 우회거리 = (출발→들름→도착) − (출발→도착). 우회거리 ≤ 한도면 골든존.
좌표는 입력으로 받는다(지명만으로 좌표를 짐작하지 않는다).
"""
import math

from blocks import block

상태들 = ("IDLE_VECTOR", "VALIDATED_CANDIDATE", "REJECTED", "DEAL_LOCKED_AND_SETTLEMENT_QUEUED", "PAID")
허용전이 = {
    "IDLE_VECTOR": {"VALIDATED_CANDIDATE", "REJECTED"},
    "VALIDATED_CANDIDATE": {"DEAL_LOCKED_AND_SETTLEMENT_QUEUED", "REJECTED"},
    "DEAL_LOCKED_AND_SETTLEMENT_QUEUED": {"PAID"},
}


def km(a, b):
    """두 위경도 사이 대원거리(km), 지구 반지름 6371km."""
    (la1, lo1), (la2, lo2) = map(lambda p: (math.radians(p[0]), math.radians(p[1])), (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def 전이(before, after):
    if after not in 허용전이.get(before, set()):
        raise ValueError(f"허용되지 않은 상태 전이: {before} → {after}")
    return {"before": before, "after": after}


@block("한글구조화", needs=("요청",), gives=("벡터",),
       check=lambda: 한글구조화.fn(요청={"출발": "가", "도착": "나", "들름": "다",
                                          "출발좌표": (0, 0), "도착좌표": (0, 1), "들름좌표": (0, .5)})["벡터"]["출발"] == "가")
def 한글구조화(요청):
    """현장 요청을 한글 기준 항목(출발·도착·들름·좌표·한도)으로 정규화한다. 빠진 항목은 받지 않는다."""
    필수 = ("출발", "도착", "들름", "출발좌표", "도착좌표", "들름좌표")
    빠짐 = [k for k in 필수 if 요청.get(k) in (None, "")]
    if 빠짐:
        raise ValueError(f"한글 구조화 실패, 빠진 항목: {빠짐}")
    v = {k: 요청[k] for k in 필수}
    v["우회한도km"] = float(요청.get("우회한도km", 2.0))
    v["인증"] = 요청.get("인증", "ROUTINE_QR_IC")
    return {"벡터": v}


@block("골든존판정", needs=("벡터",), gives=("판정",),
       check=lambda: 골든존판정.fn(벡터={"출발좌표": (35.0, 128.0), "도착좌표": (35.0, 128.1),
                                          "들름좌표": (35.0, 128.05), "우회한도km": 2.0})["판정"]["golden_zone"])
def 골든존판정(벡터):
    """들르는 길이 원래 길보다 한도 이상 늘지 않으면 골든존. 규칙 통과 여부와 우회거리를 남긴다."""
    직선 = km(벡터["출발좌표"], 벡터["도착좌표"])
    경유 = km(벡터["출발좌표"], 벡터["들름좌표"]) + km(벡터["들름좌표"], 벡터["도착좌표"])
    우회 = round(경유 - 직선, 3)
    ok = 우회 <= 벡터["우회한도km"]
    return {"판정": {"detour_km": 우회, "detour_limit_km": 벡터["우회한도km"], "golden_zone": ok,
                     "rule_check_passed": ok, "drift_detected": False}}


def 로그(seq, stage, state, gov=None, value=None, nxt=None, vec=None):
    r = {"sequence_no": seq, "principle": "LIGHT_FIRST_STRONG_AND_GOOD", "main_engine": "GOING_WAY_MAIN_ENGINE",
         "hangul_pipeline_stage": stage, "state_transition": state}
    if vec:
        r["vector_summary"] = {"origin": vec["출발"], "destination": vec["도착"], "via": vec["들름"],
                               "auth_tier": vec["인증"]}
    if gov:
        r["governance_and_integrity"] = gov
    if value:
        r["value_and_settlement"] = value
    if nxt:
        r["next_actions"] = nxt
    return r


@block("고잉웨이처리", needs=("벡터", "판정"), gives=("로그열",))
def 고잉웨이처리(벡터, 판정):
    """판정을 상태 전이 두 단계와 정산 대기로 바꾼다. 골든존이 아니면 REJECTED로 끝. 지급은 사람 승인 전까지 대기."""
    seq = [로그(1, "HAN_STRUCTURED_INGEST",
               전이("IDLE_VECTOR", "VALIDATED_CANDIDATE" if 판정["golden_zone"] else "REJECTED"),
               gov={**판정, "recovery_action": "NONE"}, vec=벡터)]
    if 판정["golden_zone"]:
        seq.append(로그(2, "MATCH_AND_METER_DISPATCH",
                       전이("VALIDATED_CANDIDATE", "DEAL_LOCKED_AND_SETTLEMENT_QUEUED"),
                       value={"settlement_rule": "PRE_ANNOUNCED_CONTRIBUTION", "golden_bonus_won": None,
                              "recovery_reinvestment_ratio": None, "human_approval_required_for_final_payout": True,
                              "초안": "보너스 금액·재투자 비율은 시골 확정 전"},
                       nxt=["EMIT_KOREAN_TASK_BRIEF", "LOG_HASH_CHAIN_COMMIT", "QUEUE_RECOVERY_REINVESTMENT_RECORD"]))
    return {"로그열": seq}


def 지급승인(로그열, 승인자):
    """정산 대기 건을 사람이 승인해야만 PAID로 넘어간다."""
    last = 로그열[-1]["state_transition"]["after"]
    if not 승인자:
        raise PermissionError("최종 지급은 사람 승인 필요")
    return 로그열 + [로그(len(로그열) + 1, "HUMAN_APPROVED_PAYOUT", 전이(last, "PAID"),
                         gov={"approved_by": 승인자})]
