"""Skill 2 - enrich: look up the glossary terms said in the passage and attach their definitions.

Two modes are compared:
  systematic  every glossary term found in a passage gets its definition, in every passage
  selective   only the first mention in the meeting, at most MAX_SELECTIVE per passage,
              acronyms and multi-word terms first (the ones a reader is least likely to know)
Definitions come from the glossary only; they are shown as glossary help, never as something said.
"""
from __future__ import annotations

import re

from meeting_assistant.align import normalize
from meeting_assistant.assistant.state import Enrichment, MeetingState
from meeting_assistant.glossary import find_term_spans

name = "enrich"
description = "Glossary lookup for the terms said in the passage (systematic or selective)."
MAX_SELECTIVE = 5


def lookup(segments, glossary: list[dict]) -> dict[str, list[str]]:
    """Tool: term -> ids of the segments where it is said (only terms that have a definition)."""
    found: dict[str, list[str]] = {}
    for seg in segments:
        for _, _, term in find_term_spans(normalize(seg.text), glossary):
            ids = found.setdefault(term, [])
            if seg.id not in ids:
                ids.append(seg.id)
    return found


def definitions(glossary: list[dict]) -> dict[str, dict]:
    """normalised term -> entry with a definition."""
    return {" ".join(normalize(e["term"])): e for e in glossary if e.get("definition")}


def _priority(term: str, n_segments: int) -> tuple:
    acronym = bool(re.fullmatch(r"[A-Z0-9][A-Z0-9 &/-]{1,9}", term.split(" (")[0]))
    return (not acronym, -len(term.split()), -n_segments, term)


def run(state: MeetingState, rt) -> None:
    if state.enrichment == "none":
        rt.tracer.record("skill_finished", skill=name, mode="none", added=0)
        return
    defs = definitions(rt.glossary)
    found = lookup(state.chunk_segments(), rt.glossary)
    candidates = {t: ids for t, ids in found.items() if " ".join(normalize(t)) in defs}
    if state.enrichment == "selective":
        already = state.defined_terms()
        candidates = {t: ids for t, ids in candidates.items() if t not in already}
        chosen = sorted(candidates, key=lambda t: _priority(t, len(candidates[t])))[:MAX_SELECTIVE]
    else:
        chosen = sorted(candidates)
    for term in chosen:
        e = defs[" ".join(normalize(term))]
        state.enrichments.append(Enrichment(term=term, definition=e["definition"], category=e.get("category"),
                                            segment_ids=candidates[term], chunk=state.current_chunk))
    rt.tracer.record("skill_finished", skill=name, mode=state.enrichment, terms_found=len(found),
                     with_definition=len(candidates), added=len(chosen), terms=chosen)
