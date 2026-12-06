"""블록 — 레고 한 조각이자 한글 한 음절.

모아쓰기가 곧 규격이다.
  needs (초성) : 받는 것
  run   (중성) : 하는 일
  gives (종성) : 남기는 것 — 종성부용초성: 남긴 것이 다음 블록이 받는 것이 된다
note  (해례)   : 왜·어떻게·언제 쓰는지. 해례 없는 블록은 판이 받지 않는다.
kind  (제자)   : 기본 / 가획(기본에 획을 더한 판, 같은 규격) / 이체(규칙 밖, 드러내 표시)
check(선택)    : 자가점검. 꽂거나 갈아 끼울 때 반드시 통과해야 한다.
"""
from dataclasses import dataclass
from typing import Callable

종류 = ("기본", "가획", "이체")


@dataclass
class Block:
    name: str
    needs: tuple
    gives: tuple
    fn: Callable[..., dict]
    version: str = "1"
    check: Callable[[], bool] | None = None
    note: str = ""
    kind: str = "기본"

    def __post_init__(self):
        if self.kind not in 종류:
            raise ValueError(f"{self.name}: 제자 종류는 {종류} 중 하나")

    def run(self, **inputs) -> dict:
        missing = [n for n in self.needs if n not in inputs]
        if missing:
            raise KeyError(f"{self.name}: 돌기 없음 {missing}")
        out = self.fn(**{n: inputs[n] for n in self.needs})
        if not isinstance(out, dict):
            raise TypeError(f"{self.name}: dict를 돌려줘야 함")
        lack = [g for g in self.gives if g not in out]
        if lack:
            raise KeyError(f"{self.name}: 약속한 홈을 안 줌 {lack}")
        return {g: out[g] for g in self.gives}

    def selftest(self) -> bool:
        return True if self.check is None else bool(self.check())

    @property
    def spec(self) -> tuple:
        """규격: 같은 규격이면 서로 갈아 끼울 수 있다."""
        return (tuple(sorted(self.needs)), tuple(sorted(self.gives)))


def block(name: str, needs=(), gives=(), version="1", check=None, note="", kind="기본"):
    """함수 위에 붙이면 블록이 된다. 함수의 설명글이 곧 해례다.

    @block("판정", needs=("측정값", "기준"), gives=("판정",))
    def judge(측정값, 기준):
        '''측정값이 기준 이하면 적합. 성능점검 판정에 쓴다.'''
        return {"판정": "적합" if 측정값 <= 기준 else "부적합"}
    """
    def wrap(fn):
        return Block(name, tuple(needs), tuple(gives), fn, version, check,
                     note or (fn.__doc__ or "").strip(), kind)
    return wrap
