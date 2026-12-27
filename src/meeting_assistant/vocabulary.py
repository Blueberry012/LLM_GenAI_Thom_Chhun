"""Vocabulary adaptation for Whisper: turn a domain glossary into a prompt or a hotword list.

Whisper only reads the last ~223 tokens of its prompt, so the term list is cut to a token budget.
Two orderings are available:
  - "glossary": the glossary order, cut at the budget;
  - "priority": first the terms the glossary flags as known speech-to-text confusions, then acronyms
    and terms with capitals or digits (names, codes), then the rest.
"""
from __future__ import annotations

import re

from meeting_assistant.glossary import load_glossary

PROMPT_HEAD = "Échange en français, finance et banque. Vocabulaire : "
MAX_PROMPT_TOKENS = 200  # below Whisper's 223-token prompt window, leaves room for the separators


def _display(term: str) -> str:
    """'Cour de justice de l’Union européenne (CJUE)' -> 'Cour de justice de l’Union européenne (CJUE)';
    'Visa / Mastercard' -> 'Visa, Mastercard'."""
    return re.sub(r"\s*/\s*", ", ", term.strip())


def _is_special(term: str) -> bool:
    return bool(re.search(r"[A-Z]{2,}|\d", term)) or any(w[:1].isupper() for w in term.split()[1:])


def ordered_terms(glossary: list[dict], order: str = "priority") -> list[str]:
    terms = [e for e in glossary if e.get("definition") or e.get("variants")]
    if order == "priority":
        terms = sorted(terms, key=lambda e: (not e["variants"], not _is_special(e["term"])))
    seen, out = set(), []
    for e in terms:
        t = _display(e["term"])
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def build_prompt(terms: list[str], count_tokens, budget: int = MAX_PROMPT_TOKENS) -> tuple[str, list[str]]:
    """Longest prefix of `terms` whose prompt fits in `budget` tokens. Returns (prompt, kept terms)."""
    kept: list[str] = []
    for t in terms:
        candidate = PROMPT_HEAD + ", ".join(kept + [t]) + "."
        if count_tokens(candidate) > budget:
            break
        kept.append(t)
    return PROMPT_HEAD + ", ".join(kept) + ".", kept


def glossary_terms(path, part: str | None = None, order: str = "priority") -> list[str]:
    return ordered_terms(load_glossary(path, part), order)
