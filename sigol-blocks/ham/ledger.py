"""函 — 귀중한 것을 담는 상자.

항해일지: HMAC 서명 해시 사슬, 추가 전용. 한 줄만 고쳐도 verify에서 잡힌다.
금고   : 문서 원본은 금고에, 일지에는 그 해시만 싣는다.
파일로 저장하고 다시 열 수 있다(JSON Lines) — 함은 내려도 기록은 남는다.
"""
import hashlib
import hmac
import json
import os
import time

KEY = os.environ.get("SIGOL_HAM_KEY", "dev-key-change-me").encode()


def _sign(body: dict) -> str:
    raw = json.dumps(body, ensure_ascii=False, sort_keys=True).encode()
    return hmac.new(KEY, raw, hashlib.sha256).hexdigest()[:24]


class Ledger:
    def __init__(self, path: str | None = None):
        self.path = path
        self.rows: list[dict] = []
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.rows = [json.loads(line) for line in f if line.strip()]

    def write(self, 문장: str, **data) -> dict:
        if not 문장.endswith("함"):
            raise ValueError("끝맺지 않은 문장은 기록하지 않음: " + 문장)
        prev = self.rows[-1]["sig"] if self.rows else "0" * 24
        body = {"n": len(self.rows), "t": round(time.time(), 3), "문장": 문장, "data": data, "prev": prev}
        row = {**body, "sig": _sign(body)}
        self.rows.append(row)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def verify(self) -> tuple[bool, int | None]:
        prev = "0" * 24
        for row in self.rows:
            body = {k: v for k, v in row.items() if k != "sig"}
            if body["prev"] != prev or _sign(body) != row["sig"]:
                return False, row["n"]
            prev = row["sig"]
        return True, None

    def 문장들(self) -> list[str]:
        return [r["문장"] for r in self.rows]


class Vault:
    def __init__(self):
        self.box: dict[str, bytes] = {}

    def put(self, content: bytes | str) -> str:
        b = content.encode() if isinstance(content, str) else content
        h = hashlib.sha256(b).hexdigest()[:16]
        self.box[h] = b
        return h

    def get(self, h: str) -> bytes:
        b = self.box[h]
        if hashlib.sha256(b).hexdigest()[:16] != h:
            raise ValueError("금고 원본 변조됨")
        return b
