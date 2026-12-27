"""Checks applied by code to everything the model returns, before it enters the state.

The model is never trusted for: segment ids (must exist), quotes (must really be in the cited
segments), who / when (kept only if said in the cited segments), timestamps (taken from the segments).
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from meeting_assistant.align import normalize
from meeting_assistant.assistant.state import ITEM_TYPES, Item, MeetingState, Segment
from meeting_assistant.glossary import stem

MIN_QUOTE_SUPPORT = 0.8      # share of the quote's words found, in order, in the cited segments
MAX_QUOTE_WINDOW = 4         # consecutive segments searched when the model cites the wrong ones
SAME_ITEM = 0.85             # two items of the same type this similar are duplicates
EMPTY = {"", "null", "none", "aucun", "aucune", "non précisé", "non précisée", "non mentionné", "non mentionnée",
         "non spécifié", "non spécifiée", "inconnu", "n/a", "na", "-", "?"}


def support(quote: str, text: str) -> float:
    q, t = normalize(quote), normalize(text)
    if not q:
        return 0.0
    blocks = SequenceMatcher(None, q, t, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks) / len(q)


def locate(quote: str, segments: list[Segment]) -> list[Segment]:
    """Smallest run of consecutive segments that contains the quote, or []."""
    for size in range(1, MAX_QUOTE_WINDOW + 1):
        for i in range(len(segments) - size + 1):
            window = segments[i:i + size]
            if support(quote, " ".join(s.text for s in window)) >= MIN_QUOTE_SUPPORT:
                return window
    return []


def said(value: str, text: str) -> bool:
    v = [stem(t) for t in normalize(value)]
    t = [stem(x) for x in normalize(text)]
    return bool(v) and any(t[i:i + len(v)] == v for i in range(len(t) - len(v) + 1))


OPEN_MARK = re.compile(r"\?|\bquestions?\b|reste(?:nt)? à|\bà (?:définir|trancher|voir|préciser|décider|valider)\b"
                       r"|plus tard|pas encore|on verra|en suspens", re.IGNORECASE)
MAX_ITEM_SHARE = 0.5         # more items than half the passage's segments = the model copied the passage
MIN_ITEMS_FOR_COPY = 4


def copied_passage(n_items: int, n_segments: int) -> bool:
    return n_items > max(MIN_ITEMS_FOR_COPY, MAX_ITEM_SHARE * n_segments)


SEGMENT_MARK = re.compile(r"\[S\d+(?: [\d:]+)?\]\s*")


def clean(value) -> str | None:
    """None for empty / "non précisé"; drops the [S014 01:30] marks the model copies from the prompt."""
    if not isinstance(value, str):
        return None
    value = re.sub(r"\s+", " ", SEGMENT_MARK.sub("", value)).strip()
    return None if value.lower() in EMPTY else value


def check_item(raw: dict, state: MeetingState, chunk: int) -> tuple[Item | None, str]:
    """(item or None, reason). The item id is left empty: the caller numbers accepted items."""
    kind, what, quote = raw.get("type"), clean(raw.get("what")), clean(raw.get("quote"))
    if kind not in ITEM_TYPES:
        return None, f"type inconnu : {kind!r}"
    if not what or not quote:
        return None, "description ou citation vide"
    segs = state.chunk_segments(chunk)
    cited = [s for s in segs if s.id in set(raw.get("segments") or [])]
    notes = []
    if not cited or support(quote, " ".join(s.text for s in cited)) < MIN_QUOTE_SUPPORT:
        cited = locate(quote, segs)
        if not cited:
            return None, "citation introuvable dans le passage"
        notes.append("segments cités corrigés d'après la citation")
    text = " ".join(s.text for s in cited)
    if kind == "open_question" and not OPEN_MARK.search(text):
        return None, "question ouverte sans question posée ni point laissé en suspens"
    fields = {}
    for key, label in (("who", "responsable"), ("when", "échéance")):
        value = clean(raw.get(key))
        if value and not said(value, text):
            notes.append(f"{label} « {value} » non dit dans la citation : retiré")
            value = None
        fields[key] = value
    ids = [s.id for s in cited]
    for other in state.items:
        same_source = bool(set(other.segment_ids) & set(ids)) and (
            support(other.quote, quote) >= MIN_QUOTE_SUPPORT or support(quote, other.quote) >= MIN_QUOTE_SUPPORT)
        same_text = other.type == kind and SequenceMatcher(None, other.what.lower(), what.lower()).ratio() >= SAME_ITEM
        if same_source or same_text:  # one sentence gives one item, whatever its type
            return None, f"doublon de {other.id}"
    start, end = state.span(ids)
    return Item(id="", type=kind, what=what, quote=quote, segment_ids=ids, start=start, end=end, chunk=chunk,
                notes=notes, **fields), "ok"


def check_summary(points: list, state: MeetingState, max_points: int = 8, max_chars: int = 300) -> tuple[list, list]:
    """(kept points, refused points with reason). Each point must cite segments already processed."""
    known = {sid for ids in state.chunks[:state.current_chunk + 1] for sid in ids}
    kept, refused = [], []
    for p in points if isinstance(points, list) else []:
        text = clean(p.get("text")) if isinstance(p, dict) else None
        ids = [i for i in (p.get("segments") or []) if i in known] if isinstance(p, dict) else []
        if not text:
            refused.append({"point": p, "reason": "texte vide"})
        elif not ids:
            refused.append({"point": p, "reason": "aucun segment valide cité"})
        elif len(kept) >= max_points:
            refused.append({"point": p, "reason": f"plus de {max_points} points"})
        else:
            kept.append({"text": text[:max_chars], "segment_ids": ids})
    return kept, refused
