"""Everything the assistant knows about one meeting, saved as runs/<run>/state.json.

What was SAID (segments: Whisper text with timestamps) is kept apart from what was GENERATED
(summary, items, enrichments). Every generated element points to the segments that support it;
timestamps always come from the segments, never from the model.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from meeting_assistant.paths import read_json, write_json

ITEM_TYPES = ("decision", "action", "open_question")
ITEM_STATUS = ("proposé", "validé", "rejeté")
ENRICHMENT_MODES = ("none", "systematic", "selective")


def clock(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600}:{t // 60 % 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d}"


@dataclass
class Segment:  # said
    id: str
    start: float
    end: float
    text: str


@dataclass
class Enrichment:  # generated from the glossary, never presented as said
    term: str
    definition: str
    category: str | None
    segment_ids: list[str]
    chunk: int


@dataclass
class Item:  # generated, must be validated by a person
    id: str
    type: str
    what: str
    who: str | None
    when: str | None
    quote: str
    segment_ids: list[str]
    start: float
    end: float
    chunk: int
    status: str = "proposé"
    notes: list[str] = field(default_factory=list)


@dataclass
class MeetingState:
    meeting_id: str
    glossary: str                     # path of the glossary JSON
    part: str | None = None           # glossary part (podcast episodes share one glossary)
    audio: str | None = None
    transcript: str | None = None     # saved Whisper result to reuse instead of the audio
    enrichment: str = "selective"
    llm: str = "qwen3:4b"
    chunk_seconds: float = 90.0

    segments: list[Segment] = field(default_factory=list)
    chunks: list[list[str]] = field(default_factory=list)   # segment ids per processed passage
    current_chunk: int = 0
    summary: list[dict] = field(default_factory=list)       # [{text, segment_ids}]
    items: list[Item] = field(default_factory=list)
    enrichments: list[Enrichment] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)      # model outputs refused by the checks

    status: str = "running"
    error: str = ""
    visited_nodes: list[str] = field(default_factory=list)
    transitions: list[dict] = field(default_factory=list)
    timings: dict = field(default_factory=lambda: {"asr_s": 0.0, "llm_s": 0.0, "llm_calls": 0})

    # --- helpers ---------------------------------------------------------------------------------------
    def segment(self, sid: str) -> Segment | None:
        return next((s for s in self.segments if s.id == sid), None)

    def chunk_segments(self, k: int | None = None) -> list[Segment]:
        ids = self.chunks[self.current_chunk if k is None else k]
        return [s for s in self.segments if s.id in ids]

    def span(self, ids: list[str]) -> tuple[float, float]:
        segs = [self.segment(i) for i in ids]
        return min(s.start for s in segs), max(s.end for s in segs)

    def defined_terms(self) -> set[str]:
        return {e.term for e in self.enrichments}

    # --- save / load -----------------------------------------------------------------------------------
    def save(self, path: Path) -> None:
        write_json(path, asdict(self))

    @classmethod
    def load(cls, path: Path) -> "MeetingState":
        raw = read_json(path)
        raw["segments"] = [Segment(**s) for s in raw.get("segments", [])]
        raw["items"] = [Item(**i) for i in raw.get("items", [])]
        raw["enrichments"] = [Enrichment(**e) for e in raw.get("enrichments", [])]
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in raw.items() if k in known})
