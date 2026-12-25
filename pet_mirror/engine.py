"""PET-Mirror processing engine.

Pipeline (see PET_MIRROR):
capture -> normalize -> retrieve_context -> generate_candidates
-> compare -> validate -> decide -> execute -> trace -> learn
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from .models import Action, Context, Input, Interpretation, Learning, Result, Trace

HIGH_CONFIDENCE = 0.8   # act directly
MID_CONFIDENCE = 0.5    # check context first; below this: ask, never guess


class PetMirror:
    def __init__(self, executor: Optional[Callable[[Action], Result]] = None):
        self.executor = executor or (lambda a: Result(ok=True, output=a))
        self.learnings: Dict[str, Learning] = {}
        self.traces: List[Trace] = []

    # 1. capture: keep the original text untouched
    def capture(self, raw_text: str, source: str = "stt") -> Input:
        return Input(raw_text=raw_text, source=source)

    # 2. normalize: detect obvious STT noise without rewriting the INPUT
    def normalize(self, inp: Input) -> str:
        return " ".join(inp.raw_text.split())

    # 3. retrieve_context: only what is needed
    def retrieve_context(self, ctx: Optional[Context], text: str) -> Context:
        ctx = ctx or Context()
        return Context(
            recent_turns=ctx.recent_turns[-3:],
            user_terms={k: v for k, v in ctx.user_terms.items() if k in text},
            task_goal=ctx.task_goal,
        )

    # 4. generate_candidates: the learned reading goes first if it matches
    def generate_candidates(self, text: str, ctx: Context) -> List[Interpretation]:
        cands: List[Interpretation] = []
        learned = self.learnings.get(text)
        if learned:
            cands.append(Interpretation(learned.preferred_text, 0.9,
                                        f"learned from {learned.hits} correction(s)"))
        for term, meaning in ctx.user_terms.items():
            cands.append(Interpretation(text.replace(term, meaning), 0.6,
                                        f"user term '{term}'"))
        cands.append(Interpretation(text, 0.4, "literal reading"))
        return cands

    # 5. compare: adjust scores against context and past success
    def compare(self, cands: List[Interpretation], ctx: Context) -> List[Interpretation]:
        goal = (ctx.task_goal or "").lower()
        for c in cands:
            if goal and any(w in c.text.lower() for w in goal.split()):
                c.confidence = min(1.0, c.confidence + 0.1)
                c.basis += "; matches task goal"
        return sorted(cands, key=lambda c: c.confidence, reverse=True)

    # 6. validate: drop empty or duplicate candidates
    def validate(self, cands: List[Interpretation]) -> List[Interpretation]:
        seen, out = set(), []
        for c in cands:
            if c.text.strip() and c.text not in seen:
                seen.add(c.text)
                out.append(c)
        return out

    # 7. decide: CONFIDENCE GATE
    def decide(self, cands: List[Interpretation]):
        if not cands:
            return None, "ask"
        top = cands[0]
        if top.confidence >= HIGH_CONFIDENCE:
            return top, "confirmed"
        if top.confidence >= MID_CONFIDENCE:
            return top, "context_check"
        return None, "ask"          # low confidence: no guessing

    # 8. execute
    def execute(self, chosen: Optional[Interpretation]) -> Optional[Result]:
        if chosen is None:
            return None
        return self.executor(Action(name="run", payload={"text": chosen.text}))

    # 9. trace + 10. learn
    def trace(self, inp: Input, cands, chosen, decision, notes=None) -> Trace:
        t = Trace(inp.raw_text, cands, chosen, decision, notes or [])
        self.traces.append(t)
        return t

    def learn_from_correction(self, raw_text: str, correct_text: str) -> Learning:
        """Called only when the user states the real meaning. Writes LEARNING."""
        key = " ".join(raw_text.split())
        prev = self.learnings.get(key)
        if prev and prev.preferred_text == correct_text:
            prev.hits += 1
            return prev
        self.learnings[key] = Learning(key, correct_text)
        return self.learnings[key]

    # Full pipeline
    def PET_MIRROR(self, raw_text: str, ctx: Optional[Context] = None,
                   source: str = "stt"):
        inp = self.capture(raw_text, source)
        text = self.normalize(inp)
        c = self.retrieve_context(ctx, text)
        cands = self.generate_candidates(text, c)
        cands = self.compare(cands, c)
        cands = self.validate(cands)
        chosen, decision = self.decide(cands)
        notes = []
        if decision == "context_check":
            notes.append("mid confidence: verify with context before executing")
        if decision == "ask":
            notes.append("low confidence: asking user instead of guessing")
        result = None
        if decision == "confirmed":
            result = self.execute(chosen)
        self.trace(inp, cands, chosen, decision, notes)
        return {"input": inp, "candidates": cands, "chosen": chosen,
                "decision": decision, "result": result}
