"""설계도 — 누구나 목록만 고쳐서 쌓는다.

설계도(JSON) 예:
{
  "판": "FOR-X 점검",
  "블록": ["examples.forx:검증", "examples.forx:판정", "examples.forx:문장"],
  "예비": {"판정": ["examples.forx:판정_보수"]}
}
"모듈:블록이름" 한 줄이 블록 하나다. 순서는 판이 스스로 정한다.
"""
import importlib
import json

from .block import Block
from .board import Board


def load_block(ref: str) -> Block:
    mod, _, attr = ref.partition(":")
    b = getattr(importlib.import_module(mod), attr)
    if not isinstance(b, Block):
        raise TypeError(f"{ref}는 블록이 아님")
    return b


def build(plan: dict | str) -> Board:
    if isinstance(plan, str):
        with open(plan, encoding="utf-8") as f:
            plan = json.load(f)
    board = Board(plan.get("판", "판"))
    for ref in plan["블록"]:
        board.add(load_block(ref))
    for slot, refs in plan.get("예비", {}).items():
        for ref in refs:
            board.spare(slot, load_block(ref))
    return board
