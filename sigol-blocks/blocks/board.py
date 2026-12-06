"""판 — 블록을 꽂는 바닥.

- add      : 블록을 꽂는다. 같은 홈을 두 블록이 내면 거절(한 홈에 한 주인).
- spare    : 예비 블록을 옆에 둔다. 규격이 같아야 받는다.
- swap     : 블록을 갈아 끼운다. 규격이 같고 자가점검을 통과해야 끼워진다. 뺀 것은 예비로 남는다.
- order    : needs/gives로 쌓는 순서를 스스로 정한다. 사람이 순서를 외울 필요 없다.
- run      : 쌓은 대로 돌린다. 블록이 터지면 예비로 갈아 끼우고 그 칸만 다시 돈다.
- log      : 모든 꽂기·빼기·돌기를 해시 사슬로 남긴다(한 줄만 고쳐도 verify에서 잡힘).
"""
import hashlib
import json
import time

from .block import Block


class BoardError(Exception):
    pass


class Board:
    def __init__(self, name: str = "판"):
        self.name = name
        self.blocks: dict[str, Block] = {}
        self.spares: dict[str, list[Block]] = {}
        self.log: list[dict] = []

    # ── 기록 ──────────────────────────────────────────
    def _write(self, act: str, **data):
        prev = self.log[-1]["hash"] if self.log else "0" * 16
        rec = {"n": len(self.log), "t": round(time.time(), 3), "act": act, **data, "prev": prev}
        rec["hash"] = hashlib.sha256(json.dumps(rec, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]
        self.log.append(rec)

    def verify(self) -> bool:
        prev = "0" * 16
        for rec in self.log:
            body = {k: v for k, v in rec.items() if k != "hash"}
            if body["prev"] != prev:
                return False
            h = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()[:16]
            if h != rec["hash"]:
                return False
            prev = h
        return True

    # ── 꽂기 ──────────────────────────────────────────
    def _owner_of(self, port: str):
        for b in self.blocks.values():
            if port in b.gives:
                return b.name
        return None

    @staticmethod
    def _해례(b: Block):
        if len(b.note.strip()) < 4:
            raise BoardError(f"{b.name}: 해례(왜·어떻게 쓰는지) 없음, 받지 않음")

    def add(self, b: Block) -> "Board":
        if b.name in self.blocks:
            raise BoardError(f"이미 꽂힌 이름: {b.name} (갈려면 swap)")
        for g in b.gives:
            owner = self._owner_of(g)
            if owner:
                raise BoardError(f"홈 '{g}'은 이미 {owner}의 것")
        self._해례(b)
        if not b.selftest():
            raise BoardError(f"{b.name}: 자가점검 실패, 꽂지 않음")
        self.blocks[b.name] = b
        self._write("꽂음", block=b.name, v=b.version)
        return self

    def spare(self, slot: str, b: Block) -> "Board":
        cur = self.blocks.get(slot)
        if cur is None:
            raise BoardError(f"빈 칸: {slot}")
        if b.spec != cur.spec:
            raise BoardError(f"{b.name}: 규격 다름 {b.spec} ≠ {cur.spec}")
        self.spares.setdefault(slot, []).append(b)
        self._write("예비둠", slot=slot, block=b.name, v=b.version)
        return self

    def swap(self, slot: str, b: Block, why: str = "") -> Block:
        cur = self.blocks.get(slot)
        if cur is None:
            raise BoardError(f"빈 칸: {slot}")
        if b.spec != cur.spec:
            raise BoardError(f"{b.name}: 규격 다름, 끼울 수 없음")
        self._해례(b)
        if not b.selftest():
            raise BoardError(f"{b.name}: 자가점검 실패, 끼우지 않음")
        self.blocks[slot] = b
        self.spares.setdefault(slot, []).append(cur)      # 뺀 것은 버리지 않고 예비로
        self._write("갈아끼움", slot=slot, out=f"{cur.name}@{cur.version}", into=f"{b.name}@{b.version}", why=why)
        return cur

    def remove(self, slot: str) -> Block:
        b = self.blocks.pop(slot)
        self._write("뺌", slot=slot)
        return b

    # ── 쌓는 순서 ─────────────────────────────────────
    def order(self, given=()) -> list[str]:
        have = set(given)
        left = dict(self.blocks)
        seq = []
        while left:
            ready = [k for k, b in left.items() if set(b.needs) <= have]
            if not ready:
                lack = {k: sorted(set(b.needs) - have) for k, b in left.items()}
                raise BoardError(f"쌓을 수 없음, 돌기 부족: {lack}")
            for k in sorted(ready):
                seq.append(k)
                have |= set(left.pop(k).gives)
        return seq

    # ── 돌리기 ────────────────────────────────────────
    def run(self, **given) -> dict:
        ctx = dict(given)
        for slot in self.order(given.keys()):
            b = self.blocks[slot]
            try:
                out = b.run(**ctx)
            except Exception as e:
                self._write("터짐", slot=slot, block=b.name, err=f"{type(e).__name__}: {e}")
                out = self._heal(slot, ctx, e)
            ctx.update(out)
        self._write("돌림", order=self.order(given.keys()))
        return ctx

    def _heal(self, slot, ctx, err):
        for sp in list(self.spares.get(slot, [])):
            try:
                out = sp.run(**ctx)
            except Exception:
                continue
            self.spares[slot].remove(sp)
            self.swap(slot, sp, why=f"자동 교체: {type(err).__name__}")
            return out
        raise BoardError(f"{slot}: 터졌고 맞는 예비가 없음 ({err})")

    # ── 보기 ──────────────────────────────────────────
    def map(self) -> str:
        lines = [f"[{self.name}]"]
        for k in self.order(self._inputs()):
            b = self.blocks[k]
            sp = len(self.spares.get(k, []))
            tag = "" if b.kind == "기본" else f" [{b.kind}]"
            lines.append(f"  {k}@{b.version}{tag}  {','.join(b.needs) or '-'} → {','.join(b.gives)}" + (f"  (예비 {sp})" if sp else ""))
        return "\n".join(lines)

    def _inputs(self):
        gives = {g for b in self.blocks.values() for g in b.gives}
        return {n for b in self.blocks.values() for n in b.needs} - gives
