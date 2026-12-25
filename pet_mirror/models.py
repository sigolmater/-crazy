"""PET-Mirror core data objects.

INPUT is immutable and holds only what the user actually said.
INTERPRETATION is a separate object and never overwrites INPUT.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import time


@dataclass(frozen=True)
class Input:
    """INPUT: the raw utterance, preserved verbatim."""
    raw_text: str
    source: str = "stt"
    timestamp: float = field(default_factory=time.time)


@dataclass
class Context:
    """CONTEXT: the surrounding conversation and work state."""
    recent_turns: List[str] = field(default_factory=list)
    user_terms: Dict[str, str] = field(default_factory=dict)   # user term -> meaning
    task_goal: Optional[str] = None


@dataclass
class Interpretation:
    """INTERPRETATION: one candidate reading of the input."""
    text: str
    confidence: float                 # 0.0 .. 1.0
    basis: str = ""                   # why this candidate exists


@dataclass
class Trace:
    """TRACE: why a decision was made. Learning is derived from this."""
    input_raw: str
    candidates: List[Interpretation]
    chosen: Optional[Interpretation]
    decision: str                     # "confirmed" | "context_check" | "ask" | "hold"
    notes: List[str] = field(default_factory=list)


@dataclass
class Action:
    """ACTION: what will actually be executed."""
    name: str
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Result:
    """RESULT: outcome of an action."""
    ok: bool
    output: Any = None
    error: Optional[str] = None


@dataclass
class Learning:
    """LEARNING: an improvement carried to the next decision."""
    raw_pattern: str                  # the INPUT text pattern
    preferred_text: str               # the interpretation that proved correct
    hits: int = 1
