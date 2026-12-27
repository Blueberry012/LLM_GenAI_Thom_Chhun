"""Glossary helpers: merge definitions and spoken variants, find terms in a text."""
from __future__ import annotations

import json
import re
from pathlib import Path

from meeting_assistant.align import normalize


def load_glossary(path: Path, part_prefix: str | None = None) -> list[dict]:
    """One entry per term: {term, definition, variants, category}. `part_prefix` keeps one episode's terms."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if part_prefix:
        raw = [e for e in raw if (e.get("part") or "").upper().startswith(part_prefix.upper())]
    terms: dict[str, dict] = {}
    for e in raw:
        t = terms.setdefault(e["term"], {"term": e["term"], "definition": None, "variants": [], "category": None})
        if e["kind"] == "definition":
            t["definition"], t["category"] = e["definition"], e["category"]
        else:
            t["variants"] += [v for v in e["variants"] if v not in t["variants"]]
    return list(terms.values())


def surface_forms(term: str) -> list[str]:
    """'KYC (Know Your Customer)' -> ['KYC (Know Your Customer)', 'KYC', 'Know Your Customer']; same for '/'."""
    forms = {term}
    m = re.match(r"^(.*?)\s*\((.*?)\)\s*$", term)
    if m:
        forms |= {m.group(1), m.group(2)}
    for f in list(forms):
        if "/" in f:
            forms |= {p.strip() for p in f.split("/")}
    return [f for f in forms if f.strip()]


def stem(token: str) -> str:
    """Drop French plural / feminine endings so that "renforcées" matches "renforcée" and
    "cartes bancaires" matches "carte bancaire". Short words (le, les, des) are left alone."""
    if len(token) <= 3:
        return token
    token = re.sub(r"[sx]$", "", token)
    return re.sub(r"e$", "", token) if len(token) > 3 else token


def find_term_spans(text_tokens: list[str], glossary: list[dict]) -> list[tuple[int, int, str]]:
    """Occurrences (start, end, term) in normalised tokens, ignoring plural / feminine endings.
    Longest match wins: "LCB-FT" is not also counted as "LCB" and "FT"; entries that differ only by
    case or by a parenthesised acronym collapse."""
    text = [stem(t) for t in text_tokens]
    candidates = []
    seen_keys: dict[str, str] = {}
    for e in glossary:
        key = " ".join(normalize(e["term"]))
        term = seen_keys.setdefault(key, e["term"])  # "Data Lineage" == "Data lineage"
        for form in surface_forms(e["term"]):
            toks = [stem(t) for t in normalize(form)]
            n = len(toks)
            for i in range(len(text) - n + 1):
                if n and text[i:i + n] == toks:
                    candidates.append((i, i + n, term))
    candidates.sort(key=lambda c: (-(c[1] - c[0]), c[0]))
    taken = [False] * len(text_tokens)
    spans = []
    for s, e, term in candidates:
        if not any(taken[s:e]):
            taken[s:e] = [True] * (e - s)
            spans.append((s, e, term))
    return sorted(spans)


def find_terms(text_tokens: list[str], glossary: list[dict]) -> dict[str, int]:
    """Count occurrences of each glossary term in normalised tokens (see find_term_spans)."""
    found: dict[str, int] = {}
    for _, _, term in find_term_spans(text_tokens, glossary):
        found[term] = found.get(term, 0) + 1
    return found
