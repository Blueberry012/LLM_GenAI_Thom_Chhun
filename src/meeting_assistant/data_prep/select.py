"""Propose evaluation excerpts (2-3 min, cut on paragraph boundaries).

Score = glossary terms in the window, minus penalties for alignment problems
(PDF/audio mismatches, poorly aligned paragraphs). Picks the best non-overlapping
windows per recording according to PLAN.

Output: data/work/excerpts_proposed.json
"""
from __future__ import annotations

import sys

from meeting_assistant.align import normalize
from meeting_assistant.glossary import find_terms, load_glossary
from meeting_assistant.paths import ALIGNED, GLOSSARIES, MANIFEST, PROPOSED, read_json, write_json

MIN_S, MAX_S = 100, 200

# recording -> list of (split, glossary part filter, forced region or None)
PLAN = {
    "ep1_cartes":       [("dev", "EPISODE I", None)],
    "ep2_productivite": [("test", "PARTIE II", None)],
    "bcbs239":          [("dev", None, None), ("test", None, "end")],  # test = action plan at the end
    "blanchiment":      [("dev", None, None), ("test", None, None)],
    "lcbft":            [("dev", None, None), ("test", None, None)],
}


def windows(turns: list[dict]):
    for i in range(len(turns)):
        for j in range(i, len(turns)):
            d = turns[j]["end"] - turns[i]["start"]
            if d > MAX_S:
                break
            if d >= MIN_S:
                yield i, j


def run(force: bool = False) -> None:
    if PROPOSED.exists() and not force:
        sys.exit(f"{PROPOSED.name} existe déjà : la sélection est validée et les extraits sont relus. "
                 "Relancer avec --force pour la refaire (il faudra alors tout relire à nouveau).")
    manifest = read_json(MANIFEST)
    proposals = []
    for rid, picks in PLAN.items():
        al = read_json(ALIGNED / f"{rid}.json")
        turns, gaps = al["turns"], al["mismatches"]
        taken: list[tuple[float, float]] = []
        for n, (split, part, region) in enumerate(picks, 1):
            gloss = load_glossary(GLOSSARIES / manifest[rid]["glossary"], part)
            best = None
            for i, j in windows(turns):
                s, e = turns[i]["start"], turns[j]["end"]
                if any(s < te and e > ts for ts, te in taken):
                    continue
                if region == "end" and j != len(turns) - 1:
                    continue
                seg = turns[i:j + 1]
                terms = find_terms(normalize(" ".join(t["text"] for t in seg)), gloss)
                bad_gaps = sum(g["n_words"] for g in gaps if s <= g["start"] < e)
                low = sum(t["match_ratio"] < 0.7 for t in seg)
                score = len(terms) - 0.2 * bad_gaps - 3 * low
                if best is None or score > best[0]:
                    best = (score, i, j, terms, bad_gaps, low)
            score, i, j, terms, bad_gaps, low = best
            s, e = turns[i]["start"], turns[j]["end"]
            taken.append((s, e))
            proposals.append({
                "excerpt_id": f"{rid}_{n}", "recording_id": rid, "split": split,
                "start": s, "end": e, "duration_s": round(e - s, 1),
                "turn_range": [i, j], "n_terms": len(terms), "terms": terms,
                "mismatch_words": bad_gaps, "low_aligned_turns": low,
                "first_words": turns[i]["text"][:90],
            })
    write_json(PROPOSED, proposals)
    for p in proposals:
        m = lambda t: f"{int(t // 60):02d}:{int(t % 60):02d}"  # noqa: E731
        print(f"{p['excerpt_id']:20s} {p['split']:4s} {m(p['start'])}-{m(p['end'])} ({p['duration_s']:.0f}s) "
              f"{p['n_terms']:2d} termes, écarts {p['mismatch_words']}  | {p['first_words'][:60]}")
    total = sum(p["duration_s"] for p in proposals)
    print(f"\n{len(proposals)} extraits, {total/60:.1f} min au total")
