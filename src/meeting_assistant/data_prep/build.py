"""Cut the selected excerpts and prepare their verbatim-reference review files.

For each excerpt in data/work/excerpts_proposed.json:
  data/dataset/audio/<id>.wav               16 kHz mono clip
  data/work/reviews/<id>.review.md    PDF text where every PDF/Whisper disagreement is marked
                                            [[@mm:ss PDF: ... | WHISPER: ...]] for a human to resolve by listening
and the excerpt's entry in data/dataset/annotations.json (other fields of the entry are kept).

Never overwrites a review file marked `statut: relu`; other existing reviews only with --force.
"""
from __future__ import annotations

import difflib
import re
import wave
from pathlib import Path

import numpy as np

from faster_whisper.audio import decode_audio

from meeting_assistant.align import normalize
from meeting_assistant.paths import (
    ALIGNED, ANNOTATIONS, AUDIO, MANIFEST, ORIGINAL, PROPOSED, REVIEWS, WHISPER_FULL, read_json, write_json)

SR = 16000
PAD = 0.4  # seconds of margin, never beyond the midpoint with the neighbouring speech

INSTRUCTIONS = """<!--
RELECTURE — écouter {wav} et corriger le texte pour qu'il soit EXACTEMENT ce qui est dit.
- Chaque [[@mm:ss PDF: ... | WHISPER: ...]] est un désaccord : le remplacer par ce qui est réellement dit
  (garder un des deux côtés, ou écrire autre chose). @mm:ss = position dans l'extrait.
- Corriger aussi le reste du texte si besoin. Garder la ponctuation, pas besoin d'être parfait dessus.
- Ne rien noter des hésitations (euh, hum) : on ne les compte pas.
- Quand c'est fini, mettre `statut: relu` ci-dessous et lancer : meeting data finalize
-->
"""


def mmss(t: float) -> str:
    return f"{int(t // 60):02d}:{int(t % 60):02d}"


def word_tokens(text: str) -> list[tuple[str, str]]:
    """Whitespace words with a comparison key (normalised form)."""
    return [(w, " ".join(normalize(w))) for w in text.split()]


def join_whisper_words(words: list[dict]) -> list[tuple[str, float]]:
    """Whisper splits "l'intégrité" into "l" + "'intégrité" and "c'est-à-dire" into pieces: glue them back."""
    out: list[list] = []
    for w in words:
        txt = w["w"]
        if out and (txt[:1] in "'’-" or out[-1][0][-1:] in "'’-"):
            out[-1][0] += txt
        else:
            out.append([txt, w["start"]])
    return [(t, s) for t, s in out]


def marked_paragraphs(turns: list[dict], hyp_words: list[dict], clip_start: float) -> tuple[list[str], int]:
    """Diff the whole excerpt at once (so words don't jump paragraphs), then split on the PDF's paragraphs."""
    ref = []  # (display word, key, turn index)
    for ti, t in enumerate(turns):
        ref += [(w, k, ti) for w, k in word_tokens(t["text"]) if k]
    hyp = [(w, " ".join(normalize(w)), s) for w, s in join_whisper_words(hyp_words)]
    hyp = [h for h in hyp if h[1]]
    sm = difflib.SequenceMatcher(a=[r[1] for r in ref], b=[h[1] for h in hyp], autojunk=False)
    paras: list[list[str]] = [[] for _ in turns]
    since_tag = [0] * len(turns)
    last_t = clip_start

    def rel(t: float) -> str:
        return mmss(max(0.0, t - clip_start))

    def maybe_tag(k: int, t: float) -> None:
        """New line + timestamp at each sentence start (except the paragraph's first, which has one)."""
        ti = ref[k][2]
        if k > 0 and ref[k - 1][2] == ti and re.search(r"[.?!…]$", ref[k - 1][0]) and since_tag[ti] >= 6:
            paras[ti].append(f"\n`@{rel(t)}`")
            since_tag[ti] = 0
        since_tag[ti] += 1

    n = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for d, r in enumerate(ref[i1:i2]):
                last_t = hyp[j1 + d][2]
                maybe_tag(i1 + d, last_t)
                paras[r[2]].append(r[0])
            continue
        n += 1
        t = hyp[j1][2] if j1 < j2 else last_t
        pdf = " ".join(r[0] for r in ref[i1:i2]) or "∅"
        whi = " ".join(h[0] for h in hyp[j1:j2]) or "∅"
        ti = ref[i1][2] if i1 < len(ref) else len(turns) - 1
        if i1 == i2 and i1 > 0:  # pure insertion: attach to the paragraph of the previous word
            ti = ref[i1 - 1][2]
        elif i1 < i2:
            maybe_tag(i1, t)
            since_tag[ti] += i2 - i1 - 1
        paras[ti].append(f"[[@{rel(t)} PDF: {pdf} | WHISPER: {whi}]]")
    return [" ".join(p).replace(" \n", "\n") for p in paras], n


def write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def run(force: bool = False) -> None:
    AUDIO.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    manifest = read_json(MANIFEST)
    proposals = read_json(PROPOSED)
    ann = read_json(ANNOTATIONS) if ANNOTATIONS.exists() else {"excerpts": []}
    existing = {e["excerpt_id"]: e for e in ann["excerpts"]}
    dataset = []
    audio_cache: dict[str, np.ndarray] = {}
    for p in proposals:
        rid, eid = p["recording_id"], p["excerpt_id"]
        al = read_json(ALIGNED / f"{rid}.json")
        hyp = read_json(WHISPER_FULL / f"{rid}.json")
        words = [w for s in hyp["segments"] for w in s["words"]]
        i, j = p["turn_range"]
        turns = al["turns"][i:j + 1]

        # Cut points: pad, but stop halfway to the previous / next spoken word.
        before = [w["end"] for w in words if w["end"] <= p["start"]]
        after = [w["start"] for w in words if w["start"] >= p["end"]]
        start = max(p["start"] - PAD, (before[-1] + p["start"]) / 2 if before else 0.0)
        end = min(p["end"] + PAD, (after[0] + p["end"]) / 2 if after else hyp["duration_s"])
        start, end = round(start, 2), round(end, 2)

        if rid not in audio_cache:
            audio_cache[rid] = decode_audio(str(ORIGINAL / manifest[rid]["audio"]), sampling_rate=SR)
        wav = AUDIO / f"{eid}.wav"
        write_wav(wav, audio_cache[rid][int(start * SR):int(end * SR)])

        clip_words = [w for w in words if w["start"] >= start and w["end"] <= end]
        review = REVIEWS / f"{eid}.review.md"
        n_marks = None
        reviewed = review.exists() and re.search(r"^statut:\s*relu", review.read_text(encoding="utf-8"), re.M)
        if not reviewed and (force or not review.exists()):
            bodies, n_marks = marked_paragraphs(turns, clip_words, start)
            parts = []
            for t, body in zip(turns, bodies):
                who = f"**{t['speaker']}** " if t.get("speaker") else ""
                parts.append(f"{who}`@{mmss(t['start'] - start)}` {body}")
            header = (f"# {eid}\n\nstatut: à relire\naudio: {wav.name}\n"
                      f"source: {manifest[rid]['audio']} [{mmss(start)} → {mmss(end)}]\n\n")
            review.write_text(INSTRUCTIONS.format(wav=wav.name) + header + "\n\n".join(parts) + "\n",
                              encoding="utf-8")

        entry = existing.get(eid, {})
        entry.update({  # paths are relative to data/dataset
            "excerpt_id": eid, "recording_id": rid, "split": p["split"],
            "audio": f"audio/{wav.name}", "text": entry.get("text"),  # set by `meeting data finalize`
            "source_audio": manifest[rid]["audio"],
            "source_start": start, "source_end": end, "duration_s": round(end - start, 1),
            "speakers": sorted({t["speaker"] for t in turns if t.get("speaker")}),
            "glossary": f"glossaries/{manifest[rid]['glossary']}",
            "review_file": f"../work/reviews/{review.name}",
        })
        dataset.append(entry)
        marks = f"{n_marks} désaccords à trancher" if n_marks is not None else "relecture existante conservée"
        print(f"{eid:20s} {p['split']:4s} {mmss(start)}-{mmss(end)} ({end - start:.0f}s)  {marks}")

    ann["excerpts"] = dataset
    write_json(ANNOTATIONS, ann)
