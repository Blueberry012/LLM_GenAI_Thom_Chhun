"""Correct mis-transcribed domain terms in a Whisper transcript with the local LLM.

The LLM only *proposes* replacements ("wrong" words in the text -> a glossary term). Code then checks
each proposal and applies only the safe ones, segment by segment, so timestamps are kept:
  - the term must be in the glossary (any of its written forms);
  - the wrong words must really be in the segment text, 1 to 5 words;
  - the wrong words must not already be a glossary term;
  - no word may be added that was not said ("entrepôts" -> "Entrepôt de données" is refused);
  - they must look like the term (letters in common, accents ignored), except a spoken acronym
    (1-2 short words, at most about twice the acronym's length).
Every proposal is kept in a trace with the reason it was accepted or rejected; every changed segment
keeps its original Whisper text next to the corrected one ("said" vs "generated").
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

from meeting_assistant.align import normalize
from meeting_assistant.glossary import find_terms, stem, surface_forms
from meeting_assistant.llm import DEFAULT_MODEL, chat_json

MAX_WRONG_WORDS = 5
MIN_SIMILARITY = 0.5
GROUP_WORDS = 60  # words of transcript sent per LLM call

SYSTEM = """Tu relis la transcription automatique d'un échange oral en français (finance, banque, conformité).
La reconnaissance vocale écrit parfois mal les termes métier : un sigle écrit comme il se prononce
(« ka i cé » au lieu de « KYC »), ou un mot qui sonne presque pareil qu'un terme du glossaire.

Ta seule tâche : trouver dans le TEXTE les mots mal transcrits qui sont en réalité un terme du GLOSSAIRE.
Règles :
- « term » : un terme du glossaire, écrit exactement comme dans le glossaire ;
- « wrong » : les mots fautifs recopiés exactement comme dans le texte (1 à 5 mots) ;
- ne corrige rien d'autre : ni grammaire, ni ponctuation, ni style, ni les mots déjà corrects ;
- en cas de doute, ne propose rien. Si tout est correct, renvoie une liste vide."""

SCHEMA = {
    "type": "object",
    "properties": {"corrections": {"type": "array", "items": {
        "type": "object",
        "properties": {"wrong": {"type": "string"}, "term": {"type": "string"}},
        "required": ["wrong", "term"]}}},
    "required": ["corrections"],
}


def glossary_prompt(glossary: list[dict]) -> str:
    lines = []
    for e in glossary:
        line = f"- {e['term']}"
        if e.get("variants"):
            line += f" (souvent mal écrit : {', '.join(e['variants'])})"
        lines.append(line)
    return "\n".join(lines)


def allowed_forms(glossary: list[dict]) -> dict[str, str]:
    """normalised written form -> form as written in the glossary (term, acronym, long name)."""
    out = {}
    for e in glossary:
        for form in surface_forms(e["term"]):
            out.setdefault(" ".join(normalize(form)), form)
    return out


def _letters(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s.lower() if c.isalnum())


def _is_acronym(form: str) -> bool:
    letters = re.sub(r"[-\s]", "", form)
    return 2 <= len(letters) <= 6 and letters.isupper()


def _pattern(wrong: str) -> re.Pattern:
    words = [re.escape(w) for w in wrong.split()]
    return re.compile(r"(?<!\w)" + r"\s+".join(words) + r"(?!\w)", re.IGNORECASE)


def _adds_words(wrong: str, form: str) -> bool:
    """True if a word of the term matches none of the words heard ("entrepôts" -> "Entrepôt de données",
    "google" -> "Google Pay"): that word was never said. Acronyms are compared letter by letter elsewhere."""
    if _is_acronym(form):
        return False
    heard = [stem(t) for t in normalize(wrong)]
    return any(not any(x == h or SequenceMatcher(None, x, h).ratio() >= 0.6 for h in heard)
               for x in (stem(t) for t in normalize(form)))


def check(proposal: dict, text: str, forms: dict[str, str], glossary: list[dict]) -> tuple[str | None, str]:
    """(form to write or None, reason)."""
    wrong, term = (proposal.get("wrong") or "").strip(), (proposal.get("term") or "").strip()
    form = forms.get(" ".join(normalize(term)))
    if not wrong or not form:
        return None, "terme hors glossaire"
    n_words = len(wrong.split())
    if n_words > MAX_WRONG_WORDS:
        return None, "trop de mots remplacés"
    if not _pattern(wrong).search(text):
        return None, "mots absents du texte"
    if [stem(t) for t in normalize(wrong)] == [stem(t) for t in normalize(form)]:
        return None, "déjà correct"
    if find_terms(normalize(wrong), glossary):
        return None, "remplacerait un autre terme du glossaire"
    if _adds_words(wrong, form):
        return None, "ajoute des mots non prononcés"
    similarity = SequenceMatcher(None, _letters(wrong), _letters(form)).ratio()
    if similarity >= MIN_SIMILARITY:
        return form, f"ressemblance {similarity:.2f}"
    if _is_acronym(form) and n_words <= 2 and len(_letters(wrong)) <= 2 * len(_letters(form)) + 1:
        return form, f"sigle prononcé (ressemblance {similarity:.2f})"
    return None, f"trop différent ({similarity:.2f})"


def groups(segments: list[dict], max_words: int = GROUP_WORDS) -> list[list[int]]:
    """Consecutive segment indexes, about `max_words` words per group."""
    out, cur, n = [], [], 0
    for i, seg in enumerate(segments):
        w = len(seg["text"].split())
        if cur and n + w > max_words:
            out.append(cur)
            cur, n = [], 0
        cur.append(i)
        n += w
    if cur:
        out.append(cur)
    return out


def correct_segments(segments: list[dict], glossary: list[dict], model: str = DEFAULT_MODEL,
                     log=print) -> dict:
    """Return {segments, text, trace, llm_seconds, calls}; input segments are not modified."""
    forms = allowed_forms(glossary)
    gloss_text = glossary_prompt(glossary)
    segs = [dict(s) for s in segments]
    trace, llm_seconds = [], 0.0
    for idx in groups(segs):
        text = " ".join(segs[i]["text"].strip() for i in idx)
        answer, info = chat_json(SYSTEM, f"GLOSSAIRE :\n{gloss_text}\n\nTEXTE :\n{text}", SCHEMA, model=model)
        llm_seconds += info["seconds"]
        for p in answer.get("corrections", []):
            form, reason = check(p, text, forms, glossary)
            entry = {"start": segs[idx[0]]["start"], "end": segs[idx[-1]]["end"], "wrong": p.get("wrong"),
                     "term": p.get("term"), "accepted": form is not None, "reason": reason, "applied": 0}
            if form:
                pat = _pattern(p["wrong"].strip())
                for i in idx:
                    new, n = pat.subn(form, segs[i]["text"])
                    if n:
                        segs[i].setdefault("whisper_text", segs[i]["text"])
                        segs[i]["text"] = new
                        entry["applied"] += n
                if not entry["applied"]:  # words split over two segments
                    entry.update(accepted=False, reason="à cheval sur deux segments")
            trace.append(entry)
            log(f"    {'OK ' if entry['accepted'] else 'non'} {entry['wrong']!r} -> {entry['term']!r} ({entry['reason']})")
    return {"segments": segs, "text": " ".join(s["text"].strip() for s in segs), "trace": trace,
            "llm_seconds": round(llm_seconds, 2), "calls": len(groups(segs))}
