"""Pre-resolve PDF/Whisper disagreements with a second, independent ASR pass (Whisper large-v2).

A marker [[@mm:ss PDF: A | WHISPER: B]] is resolved only when the second model's transcript
contains exactly one of  <left context> A <right context>  /  <left context> B <right context>.
Everything else stays for the human reviewer. Each decision is logged in
data/work/reviews/<id>.auto.json so the reviewers can spot-check it. Only files still "à relire" are touched.

Usage: meeting data auto-resolve [--model large-v2]
"""
from __future__ import annotations

import re
import unicodedata

from meeting_assistant.align import normalize
from meeting_assistant.asr import load_model, transcribe_file
from meeting_assistant.paths import ANNOTATIONS, DATASET, REVIEWS, read_json, write_json

MARK = re.compile(r"\[\[@(\d\d:\d\d) PDF: (.*?) \| WHISPER: (.*?)\]\]", re.S)
CTX = 3  # context tokens on each side


def side(s: str) -> list[str]:
    return [] if s.strip() == "∅" else normalize(s)


def context(text: str, start: int, end: int) -> tuple[list[str], list[str]]:
    """Plain-text tokens around a marker, stopping at neighbouring markers / paragraph tags."""
    left = re.split(r"\]\]|`", text[:start])[-1]
    right = re.split(r"\[\[|\n\n", text[end:])[0]
    return normalize(left)[-CTX:], normalize(right)[:CTX]


def sound_key(tokens: list[str]) -> list[str]:
    """Crude French homophone key: drop accents and silent plural/feminine endings (renforcée ≈ renforcées, au ≈ aux)."""
    out = []
    for t in tokens:
        t = unicodedata.normalize("NFD", t)
        t = "".join(c for c in t if unicodedata.category(c) != "Mn")
        t = "au" if t == "aux" else t
        t = re.sub(r"(es|e|s|x)$", "", t) if len(t) > 3 else t
        out.append(t)
    return out


def contains(hay: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return n > 0 and any(hay[i:i + n] == needle for i in range(len(hay) - n + 1))


def run(model_name: str = "large-v2") -> None:
    dataset = read_json(ANNOTATIONS)["excerpts"]
    model = None  # loaded only if a second transcription is missing
    tot_auto = tot_left = 0
    for ex in dataset:
        review = REVIEWS / f"{ex['excerpt_id']}.review.md"
        text = review.read_text(encoding="utf-8")
        if not re.search(r"^statut:\s*à relire", text, re.M):
            print(f"{ex['excerpt_id']}: déjà relu, pas touché")
            continue
        cached = REVIEWS / f"{ex['excerpt_id']}.{model_name}.json"
        if cached.exists():
            second = read_json(cached)
        else:
            model = model or load_model(model_name)
            second = transcribe_file(model, DATASET / ex["audio"])
            write_json(cached, second)
        hay = normalize(second["text"])

        log, pieces, last = [], [], 0
        for m in MARK.finditer(text):
            at, pdf, whi = m.groups()
            p_tok, w_tok = side(pdf), side(whi)
            left, right = context(text, m.start(), m.end())
            pieces.append(text[last:m.start()])
            entry = {"at": at, "pdf": pdf, "whisper": whi, "context": " ".join(left) + " … " + " ".join(right)}
            if p_tok and w_tok and sound_key(p_tok) == sound_key(w_tok):
                # Same sound, different spelling: audio can't decide, the PDF spelling wins.
                pieces.append(pdf)
                log.append({**entry, "kept": "PDF", "rule": "homophone"})
            elif p_tok and w_tok and len(p_tok) + len(w_tok) <= 3:
                # Short word swap: both Whisper models may share the same acoustic error -> human.
                pieces.append(m.group(0))
            else:
                pdf_hit = contains(hay, left + p_tok + right)
                whi_hit = contains(hay, left + w_tok + right)
                if pdf_hit != whi_hit:
                    choice = pdf if pdf_hit else whi
                    pieces.append("" if choice.strip() == "∅" else choice)
                    log.append({**entry, "kept": "PDF" if pdf_hit else "WHISPER", "rule": model_name})
                else:
                    pieces.append(m.group(0))
            last = m.end()
        pieces.append(text[last:])
        new = re.sub(r"  +", " ", "".join(pieces))
        review.write_text(new, encoding="utf-8")
        write_json(REVIEWS / f"{ex['excerpt_id']}.auto.json", {"model": model_name, "resolved": log})

        remaining = len(MARK.findall(new))
        tot_auto += len(log)
        tot_left += remaining
        kept = {k: sum(d["kept"] == k for d in log) for k in ("PDF", "WHISPER")}
        print(f"{ex['excerpt_id']:20s} tranchés auto {len(log):2d} (PDF {kept['PDF']}, WHISPER {kept['WHISPER']})"
              f"  | restent {remaining}")
    print(f"\nTotal : {tot_auto} tranchés automatiquement, {tot_left} restent pour la relecture humaine")
