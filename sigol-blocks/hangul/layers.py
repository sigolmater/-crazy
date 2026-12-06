"""한글 다중 레이어 (K-Code L1~L4) — 바이트를 한글 음절로, 열쇠로 되돌린다.

  L0 가림 : HMAC-SHA256 키스트림으로 XOR (표준 해시 기반 마스킹)
  L1 초성 : 열쇠로 섞은 19 초성 순서표 — 키 분기
  L2 중성 : 열쇠로 섞은 21 중성 순서표 — 변환 벡터
  L3 종성 : 열쇠로 섞은 28 종성 순서표 — 종성 유무까지 열쇠가 정함
  L4 교차 : 원문+열쇠 HMAC 꼬리표를 음절로 붙임(K-ID) — 한 글자만 바뀌어도 잡힘

음절 하나 = 19×21×28 = 11,172가지. 바이트열을 11,172진수로 바꿔 음절로 쓴다.
경계(검증된 것만 말함): 비밀성은 HMAC 열쇠에서 나온다. 한글 레이어는 모양을 바꾸는 층이며,
강도 수치(10^n)는 이 코드가 주장하지 않는다. 2017년 한글 초·중·종성 분리 은닉 기법 논문이 선행기술로 있다.
"""
import hashlib
import hmac
import random

from blocks import block

N_CHO, N_JUNG, N_JONG = 19, 21, 28
BASE = N_CHO * N_JUNG * N_JONG          # 11,172
TAG_SYL = 4                             # 꼬리표 음절 수


def _perm(key: bytes, label: str, n: int) -> list[int]:
    seed = int.from_bytes(hmac.new(key, label.encode(), hashlib.sha256).digest(), "big")
    p = list(range(n))
    random.Random(seed).shuffle(p)
    return p


def _stream(key: bytes, nonce: bytes, n: int) -> bytes:
    out, i = b"", 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    return out[:n]


def _to_syl(nums, P):
    cho, jung, jong = P
    return "".join(chr(0xAC00 + (cho[v // 588] * 21 + jung[(v % 588) // 28]) * 28 + jong[v % 28]) for v in nums)


def _from_syl(s, P):
    inv = [{v: i for i, v in enumerate(p)} for p in P]
    out = []
    for ch in s:
        c = ord(ch) - 0xAC00
        if not 0 <= c < BASE:
            raise ValueError(f"한글 음절이 아님: {ch!r}")
        a, b, d = c // 588, (c % 588) // 28, c % 28
        out.append(inv[0][a] * 588 + inv[1][b] * 28 + inv[2][d])
    return out


def _int_to_digits(x: int, n: int) -> list[int]:
    d = []
    for _ in range(n):
        x, r = divmod(x, BASE)
        d.append(r)
    return d[::-1]


def _digits_len(nbytes: int) -> int:
    k, cap = 0, 1
    while cap < 256 ** nbytes:
        cap *= BASE
        k += 1
    return max(k, 1)


def 감싸기(data: bytes | str, key: str, nonce: str = "0") -> str:
    """바이트 → 한글. 앞 음절 2개에 길이를 싣는다."""
    raw = data.encode() if isinstance(data, str) else data
    k, nz = key.encode(), nonce.encode()
    P = (_perm(k, "L1", N_CHO), _perm(k, "L2", N_JUNG), _perm(k, "L3", N_JONG))
    masked = bytes(a ^ b for a, b in zip(raw, _stream(k, nz, len(raw))))            # L0
    body = _int_to_digits(int.from_bytes(masked, "big"), _digits_len(len(raw))) if raw else []
    head = _int_to_digits(len(raw), 2)
    tag_int = int.from_bytes(hmac.new(k, b"L4" + nz + raw, hashlib.sha256).digest()[:6], "big")
    return _to_syl(head + body, P) + _to_syl(_int_to_digits(tag_int, TAG_SYL), P)   # L1~L4


def 풀기(text: str, key: str, nonce: str = "0") -> bytes:
    k, nz = key.encode(), nonce.encode()
    P = (_perm(k, "L1", N_CHO), _perm(k, "L2", N_JUNG), _perm(k, "L3", N_JONG))
    nums = _from_syl(text, P)
    head, rest = nums[:2], nums[2:]
    n = head[0] * BASE + head[1]
    body, tag = rest[:-TAG_SYL], rest[-TAG_SYL:]
    if len(rest) < TAG_SYL or n > len(body) * 2:       # 음절 하나는 2바이트를 못 넘음: 틀린 열쇠면 여기서 바로 멈춤
        raise ValueError("길이 불일치: 열쇠가 틀렸거나 글이 상함")
    if len(body) != (_digits_len(n) if n else 0):
        raise ValueError("길이 불일치: 열쇠가 틀렸거나 글이 상함")
    x = 0
    for v in body:
        x = x * BASE + v
    if x >= 256 ** n if n else x:
        raise ValueError("열쇠가 틀렸거나 글이 상함")
    masked = x.to_bytes(n, "big") if n else b""
    raw = bytes(a ^ b for a, b in zip(masked, _stream(k, nz, n)))
    t = 0
    for v in tag:
        t = t * BASE + v
    want = int.from_bytes(hmac.new(k, b"L4" + nz + raw, hashlib.sha256).digest()[:6], "big")
    if not hmac.compare_digest(t.to_bytes(8, "big"), want.to_bytes(8, "big")):
        raise ValueError("L4 꼬리표 불일치: 열쇠가 틀렸거나 글이 바뀜")
    return raw


@block("한글감싸기", needs=("원문", "열쇠"), gives=("한글문",),
       check=lambda: 풀기(감싸기("시험", "k"), "k") == "시험".encode())
def 한글감싸기(원문, 열쇠):
    """K-Code L0~L4로 원문을 한글 음절열로 감싼다. 같은 열쇠로만 풀린다. 현장 점검 데이터 보관·전송에 쓴다."""
    return {"한글문": 감싸기(원문, 열쇠)}


@block("한글풀기", needs=("한글문", "열쇠"), gives=("원문",),
       check=lambda: 풀기(감싸기(b"\x00\x01", "k"), "k") == b"\x00\x01")
def 한글풀기(한글문, 열쇠):
    """한글감싸기의 역. 열쇠가 틀리거나 한 글자라도 바뀌면 L4에서 멈춘다."""
    return {"원문": 풀기(한글문, 열쇠).decode("utf-8", "replace")}


# ── AI 레이어와 함께 쓰기: 초성으로 길을 고른다 (L1 라우팅) ─────────
아설순치후 = {"ㄱ": "아", "ㅋ": "아", "ㄲ": "아", "ㄴ": "설", "ㄷ": "설", "ㅌ": "설", "ㄸ": "설", "ㄹ": "설",
          "ㅁ": "순", "ㅂ": "순", "ㅍ": "순", "ㅃ": "순", "ㅅ": "치", "ㅈ": "치", "ㅊ": "치", "ㅆ": "치",
          "ㅉ": "치", "ㅇ": "후", "ㅎ": "후"}
CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"


@block("초성길", needs=("명령", "길표"), gives=("갈곳",),
       check=lambda: 초성길.fn(명령="세금", 길표={"치": "재무"})["갈곳"] == "재무")
def 초성길(명령, 길표):
    """명령 첫 음절의 초성을 해례본 오음(아설순치후)으로 나눠 맡을 곳을 고른다.
    길표는 사람이 정한다(뜻 판정이 아니라 순수한 구조 분기). 길표에 없으면 '원탁'."""
    c = 명령.strip()[:1]
    if not ("가" <= c <= "힣"):
        return {"갈곳": "원탁"}
    음 = 아설순치후[CHO[(ord(c) - 0xAC00) // 588]]
    return {"갈곳": 길표.get(음, "원탁")}
