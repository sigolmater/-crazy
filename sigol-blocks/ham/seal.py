"""~함 — 끝맺음 봉인.

모든 행위는 '~함' 문장으로 끝맺어야 기록이 된다. 끝맺지 않은 일은 없는 일이다.
조사는 받침을 보고 바르게 붙인다(한글 종성 규칙을 그대로 씀).
"""
_DIGIT_BATCHIM = {"0": True, "1": True, "2": False, "3": True, "4": False,
                  "5": False, "6": True, "7": True, "8": True, "9": False}
_DIGIT_RIEUL = {"1", "7", "8"}  # 일·칠·팔: ㄹ 받침


def batchim(word: str) -> int:
    """받침 코드(0=없음). 한글 음절이 아니면 숫자 읽기로 판단, 그 외는 없음."""
    word = word.strip()
    c = word[-1] if word else ""
    if "가" <= c <= "힣":
        return (ord(c) - 0xAC00) % 28
    if c in _DIGIT_BATCHIM:
        if not _DIGIT_BATCHIM[c]:
            return 0
        return 8 if c in _DIGIT_RIEUL else 1
    return 0


_PAIRS = {"이가": ("이", "가"), "을를": ("을", "를"), "은는": ("은", "는"), "과와": ("과", "와")}


def josa(word: str, kind: str) -> str:
    if kind == "으로":
        return "로" if batchim(word) in (0, 8) else "으로"   # ㄹ 받침은 '로'
    with_b, without_b = _PAIRS[kind]
    return with_b if batchim(word) else without_b


def won(amount: int) -> str:
    return f"{amount:,}원"


def ham(subject: str, verb: str, obj: str | None = None, how: str | None = None) -> str:
    """ham('세종대왕','승인','수입 1건') → '세종대왕이 수입 1건을 승인함'"""
    parts = [f"{subject}{josa(subject, '이가')}"]
    if obj:
        parts.append(f"{obj}{josa(obj, '을를')}")
    if how:
        parts.append(how)
    parts.append(f"{verb}함")
    return " ".join(parts)
