"""Align a reference transcript (no timestamps) on Whisper word timestamps.

1. Normalise both texts the same way (also used for WER).
2. Word-level alignment with jiwer (Levenshtein).
3. Each reference word gets the time of its matched Whisper word; unmatched words are interpolated.
4. Each reference paragraph gets [start, end]; long unmatched runs are reported as mismatches
   (text in the PDF that is not in the audio, or speech in the audio missing from the PDF).
"""
from __future__ import annotations

import re
import unicodedata

import jiwer

_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalize(text: str) -> list[str]:
    """Lower-case, split apostrophes and hyphens, drop punctuation. Returns tokens."""
    t = unicodedata.normalize("NFC", text).lower()
    t = t.replace("’", "'").replace("œ", "oe")
    t = re.sub(r"(\w)'", r"\1 ", t)          # l'économie -> l économie
    t = re.sub(r"[-–—/]", " ", t)
    t = _PUNCT.sub(" ", t)
    return t.split()


def wer_report(ref_tokens: list[str], hyp_tokens: list[str]) -> dict:
    o = jiwer.process_words(" ".join(ref_tokens), " ".join(hyp_tokens))
    return {"wer": round(o.wer, 4), "hits": o.hits, "substitutions": o.substitutions,
            "deletions": o.deletions, "insertions": o.insertions, "ref_words": len(ref_tokens)}


def align(turns: list[dict], segments: list[dict], min_gap_words: int = 8) -> dict:
    # Reference tokens, each tagged with its paragraph index.
    ref_tok, ref_turn = [], []
    for i, t in enumerate(turns):
        toks = normalize(t["text"])
        ref_tok += toks
        ref_turn += [i] * len(toks)
    # Hypothesis tokens with times (a Whisper word may give several tokens).
    hyp_tok, hyp_time = [], []
    for s in segments:
        for w in s["words"]:
            for tok in normalize(w["w"]):
                hyp_tok.append(tok)
                hyp_time.append((w["start"], w["end"]))

    o = jiwer.process_words(" ".join(ref_tok), " ".join(hyp_tok))
    ref_time: list[tuple[float, float] | None] = [None] * len(ref_tok)
    ref_ok = [False] * len(ref_tok)
    gaps = []
    for c in o.alignments[0]:
        if c.type in ("equal", "substitute"):
            for k in range(c.ref_end_idx - c.ref_start_idx):
                ref_time[c.ref_start_idx + k] = hyp_time[c.hyp_start_idx + k]
                ref_ok[c.ref_start_idx + k] = c.type == "equal"
        n_ref, n_hyp = c.ref_end_idx - c.ref_start_idx, c.hyp_end_idx - c.hyp_start_idx
        if c.type == "delete" and n_ref >= min_gap_words:
            gaps.append({"kind": "dans_pdf_pas_dans_audio", "n_words": n_ref,
                         "text": " ".join(ref_tok[c.ref_start_idx:c.ref_end_idx]), "ref_idx": c.ref_start_idx})
        if c.type == "insert" and n_hyp >= min_gap_words:
            gaps.append({"kind": "dans_audio_pas_dans_pdf", "n_words": n_hyp,
                         "start": hyp_time[c.hyp_start_idx][0], "end": hyp_time[c.hyp_end_idx - 1][1],
                         "text": " ".join(hyp_tok[c.hyp_start_idx:c.hyp_end_idx])})

    # Interpolate times of deleted reference words between their neighbours.
    known = [i for i, t in enumerate(ref_time) if t]
    for i in range(len(ref_time)):
        if ref_time[i] is None:
            prev = max((k for k in known if k < i), default=None)
            nxt = min((k for k in known if k > i), default=None)
            a = ref_time[prev][1] if prev is not None else (ref_time[nxt][0] if nxt is not None else 0.0)
            b = ref_time[nxt][0] if nxt is not None else a
            ref_time[i] = (a, b)
    for g in gaps:
        if g["kind"] == "dans_pdf_pas_dans_audio":
            g["start"], g["end"] = ref_time[g["ref_idx"]][0], ref_time[g["ref_idx"] + g["n_words"] - 1][1]

    aligned = []
    for i, t in enumerate(turns):
        idx = [k for k, ti in enumerate(ref_turn) if ti == i]
        if not idx:
            continue
        aligned.append({**t, "start": round(ref_time[idx[0]][0], 2), "end": round(ref_time[idx[-1]][1], 2),
                        "match_ratio": round(sum(ref_ok[k] for k in idx) / len(idx), 3)})
    return {"wer": wer_report(ref_tok, hyp_tok), "turns": aligned, "mismatches": gaps}
