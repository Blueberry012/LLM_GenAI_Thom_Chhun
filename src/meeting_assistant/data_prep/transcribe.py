"""Whisper (no adaptation) on every full recording, with word timestamps.
Used to timestamp the PDF transcripts and to pre-sort the review.

Usage: meeting data transcribe [--model large-v3] [--only bcbs239 ...] [--force]
Output: data/work/whisper_transcripts/<recording_id>.json
"""
from __future__ import annotations


from meeting_assistant.asr import load_model, transcribe_file
from meeting_assistant.paths import MANIFEST, ORIGINAL, WHISPER_FULL, read_json, write_json


def run(model_name: str = "large-v3", only: list[str] | None = None, force: bool = False) -> None:
    manifest = read_json(MANIFEST)
    model = load_model(model_name)
    for rid, entry in manifest.items():
        if only and rid not in only:
            continue
        dest = WHISPER_FULL / f"{rid}.json"
        if dest.exists() and not force:
            print(f"{rid}: déjà fait, ignoré")
            continue
        print(f"{rid}: transcription...", flush=True)
        result = transcribe_file(model, ORIGINAL / entry["audio"])
        result["recording_id"], result["model"] = rid, model_name
        write_json(dest, result)
        print(f"{rid}: {result['duration_s']/60:.1f} min audio, {result['elapsed_s']:.0f}s, "
              f"RTF {result['rtf']}, {len(result['segments'])} segments", flush=True)
