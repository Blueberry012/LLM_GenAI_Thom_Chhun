"""Skill 1 - transcribe: audio -> timestamped segments (what was said), cut into passages for the model."""
from __future__ import annotations

import time
from pathlib import Path

from meeting_assistant.assistant.state import MeetingState, Segment
from meeting_assistant.paths import read_json

name = "transcribe"
description = "Whisper (chunked at silences) or a saved Whisper result; segments S001... with timestamps."


def make_chunks(segments: list[Segment], max_seconds: float) -> list[list[str]]:
    """Consecutive segments, each passage at most `max_seconds` long (a longer segment stays alone)."""
    chunks: list[list[str]] = []
    start = None
    for s in segments:
        if not chunks or s.end - start > max_seconds:
            chunks.append([])
            start = s.start
        chunks[-1].append(s.id)
    return chunks


def run(state: MeetingState, rt) -> None:
    if state.transcript:
        result = read_json(Path(state.transcript))
        seconds = result.get("seconds") or result.get("elapsed_s", 0.0)
        source = "saved transcript"
    else:
        from meeting_assistant.asr import load_model, transcribe_chunked
        model = rt.whisper()
        t0 = time.perf_counter()
        result = transcribe_chunked(model, Path(state.audio))
        seconds = time.perf_counter() - t0
        source = "whisper"
    texts = [s for s in result["segments"] if s["text"].strip()]
    state.segments = [Segment(f"S{i:03d}", round(s["start"], 2), round(s["end"], 2), s["text"].strip())
                      for i, s in enumerate(texts, 1)]
    state.chunks = make_chunks(state.segments, state.chunk_seconds)
    state.timings["asr_s"] = round(seconds, 1)
    rt.tracer.record("skill_finished", skill=name, source=source, segments=len(state.segments),
                     passages=len(state.chunks), seconds=round(seconds, 1),
                     dropped_segments=len(result.get("dropped_segments", [])))
