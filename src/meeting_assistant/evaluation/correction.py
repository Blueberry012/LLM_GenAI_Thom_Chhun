"""Whisper alone vs Whisper + correction of domain terms by the local LLM.

Starts from the saved baseline transcripts (results/transcription/baseline/), so Whisper is not run
again; the latency counted is Whisper time + LLM time. Same scoring as evaluation/transcription.py,
rows added to the same metrics.csv under the variant "llm_correction".

Outputs in results/transcription/llm_correction/<excerpt>.json: corrected segments (each changed one
keeps its Whisper text), and the trace of every proposal with the reason it was accepted or rejected.

Usage: meeting eval correction [--llm qwen3:4b] [--split dev|test|all]
"""
from __future__ import annotations

import time

from meeting_assistant.correction import correct_segments
from meeting_assistant.evaluation.transcription import (OUT, excerpt_glossary, excerpts, make_row, print_row,
                                                        save, score)
from meeting_assistant.llm import DEFAULT_MODEL, LLMError, check_server
from meeting_assistant.paths import read_json, write_json

VARIANT = "llm_correction"


def run(split: str = "all", llm: str = DEFAULT_MODEL) -> int:
    try:
        check_server(llm)
    except LLMError as e:
        print(e)
        return 1
    exs = excerpts(split)
    missing = [e["excerpt_id"] for e in exs if not (OUT / "baseline" / f"{e['excerpt_id']}.json").exists()]
    if missing:
        print(f"Transcriptions de base manquantes pour {missing}. "
              f"Lance d'abord : meeting eval transcription --variants baseline")
        return 1

    rows, started = [], time.perf_counter()
    print(f"{len(exs)} extraits à corriger avec {llm}", flush=True)
    for k, ex in enumerate(exs, 1):
        base = read_json(OUT / "baseline" / f"{ex['excerpt_id']}.json")
        print(f"[{k}/{len(exs)}] {ex['excerpt_id']}", flush=True)
        try:
            out = correct_segments(base["segments"], excerpt_glossary(ex), model=llm)
        except LLMError as e:
            print(f"  arrêt : {e}")
            break
        asr_seconds = base.get("seconds") or base["elapsed_s"]
        w, ts, hyp_terms = score(ex, out["text"])
        accepted = [t for t in out["trace"] if t["accepted"]]
        write_json(OUT / VARIANT / f"{ex['excerpt_id']}.json", {
            "excerpt_id": ex["excerpt_id"], "variant": VARIANT, "llm": llm, "duration_s": base["duration_s"],
            "asr_seconds": asr_seconds, "llm_seconds": out["llm_seconds"], "llm_calls": out["calls"],
            "seconds": round(asr_seconds + out["llm_seconds"], 1),
            "proposals": len(out["trace"]), "accepted": len(accepted),
            "trace": out["trace"], "text": out["text"], "segments": out["segments"],
            "hyp_terms": hyp_terms, **ts})
        row = make_row(VARIANT, ex, base["duration_s"], asr_seconds + out["llm_seconds"], w, ts)
        rows.append(row)
        left = (time.perf_counter() - started) / k * (len(exs) - k)
        print_row(f"  {len(accepted)}/{len(out['trace'])} corrections gardées | reste ~{left / 60:4.1f} min |", row)

    if not rows:
        return 1
    save(rows)
    return 0
