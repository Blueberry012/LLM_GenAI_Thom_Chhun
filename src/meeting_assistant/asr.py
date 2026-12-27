"""Local ASR with faster-whisper: segment + word timestamps, saved as plain JSON.

Two modes:
  transcribe_file     the whole file in one call (used to timestamp the PDF transcripts)
  transcribe_chunked  speech is cut into chunks at silences (voice activity detection) and each chunk is
                      transcribed on its own, with the vocabulary prompt given again every time. This is how
                      the application works on a live meeting, and it stops Whisper from copying its own
                      previous output in a loop.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import numpy as np

from meeting_assistant import cuda_setup  # noqa: F401  (registers CUDA DLLs on Windows)
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio
from faster_whisper.vad import VadOptions, get_speech_timestamps

from meeting_assistant.paths import MODELS

SR = 16000


def load_model(name: str = "large-v3", device: str = "cuda", compute_type: str = "float16") -> WhisperModel:
    return WhisperModel(name, device=device, compute_type=compute_type, download_root=str(MODELS))


# Whisper was trained on subtitled videos and sometimes "hears" subtitle credits in silence or noise.
KNOWN_HALLUCINATIONS = re.compile(r"(?i)sous-titr|amara\.org|merci d'avoir regardé|abonnez-vous à la chaîne")


def is_hallucination(seg: dict) -> bool:
    """A known subtitle-credit phrase, or a very short segment Whisper itself rates as probably not speech."""
    if KNOWN_HALLUCINATIONS.search(seg["text"]):
        return True
    return seg["no_speech_prob"] > 0.6 and seg["end"] - seg["start"] < 1.0


def _segments_to_dicts(segments, offset: float = 0.0, first_id: int = 0) -> list[dict]:
    out = []
    for i, s in enumerate(segments):
        out.append({
            "id": first_id + i, "start": round(s.start + offset, 2), "end": round(s.end + offset, 2),
            "text": s.text.strip(), "avg_logprob": round(s.avg_logprob, 3),
            "no_speech_prob": round(s.no_speech_prob, 3),
            "words": [{"w": w.word.strip(), "start": round(w.start + offset, 2), "end": round(w.end + offset, 2),
                       "p": round(w.probability, 3)} for w in (s.words or [])],
        })
    return out


def transcribe_file(model: WhisperModel, audio: Path, *, language: str = "fr",
                    initial_prompt: str | None = None, hotwords: str | None = None,
                    beam_size: int = 5, vad_filter: bool = True) -> dict:
    """Transcribe one file in a single call."""
    settings = {"language": language, "beam_size": beam_size, "vad_filter": vad_filter,
                "initial_prompt": initial_prompt, "hotwords": hotwords, "word_timestamps": True}
    t0 = time.perf_counter()
    segments, info = model.transcribe(str(audio), **settings)
    out = _segments_to_dicts(segments)
    elapsed = time.perf_counter() - t0
    return {
        "audio": str(audio), "duration_s": round(info.duration, 2), "elapsed_s": round(elapsed, 1),
        "rtf": round(elapsed / info.duration, 3) if info.duration else None,
        "settings": settings, "text": " ".join(s["text"] for s in out), "segments": out,
    }


def speech_chunks(audio: np.ndarray, max_s: float = 25.0, min_silence_ms: int = 300) -> list[tuple[int, int]]:
    """Speech regions (in samples) grouped into chunks of at most `max_s` seconds, cut at silences."""
    regions = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=min_silence_ms, speech_pad_ms=200))
    return group_regions(regions, int(max_s * SR))


def group_regions(regions: list[dict], max_n: int) -> list[tuple[int, int]]:
    """Merge consecutive speech regions while the chunk stays within `max_n` samples."""
    chunks: list[list[int]] = []
    for r in regions:
        s, e = r["start"], r["end"]
        if chunks and e - chunks[-1][0] <= max_n:
            chunks[-1][1] = e
        else:
            chunks.append([s, e])
    out = []
    for s, e in chunks:  # a single region longer than max_s is cut hard
        while e - s > max_n:
            out.append((s, s + max_n))
            s += max_n
        out.append((s, e))
    return out


def transcribe_chunked(model: WhisperModel, audio: Path | np.ndarray, *, language: str = "fr",
                       initial_prompt: str | None = None, hotwords: str | None = None,
                       beam_size: int = 5, max_chunk_s: float = 25.0) -> dict:
    """Transcribe chunk by chunk (see module docstring). Timestamps are relative to the start of `audio`."""
    samples = decode_audio(str(audio), sampling_rate=SR) if not isinstance(audio, np.ndarray) else audio
    settings = {"language": language, "beam_size": beam_size, "initial_prompt": initial_prompt,
                "hotwords": hotwords, "word_timestamps": True, "vad_filter": False,
                "condition_on_previous_text": False}
    t0 = time.perf_counter()
    chunks = speech_chunks(samples, max_chunk_s)
    out: list[dict] = []
    dropped: list[dict] = []
    for s, e in chunks:
        segments, _ = model.transcribe(samples[s:e], **settings)
        for seg in _segments_to_dicts(segments, offset=s / SR):
            (dropped if is_hallucination(seg) else out).append(seg)
    for i, seg in enumerate(out):
        seg["id"] = i
    elapsed = time.perf_counter() - t0
    duration = len(samples) / SR
    return {
        "audio": str(audio) if not isinstance(audio, np.ndarray) else None,
        "duration_s": round(duration, 2), "elapsed_s": round(elapsed, 1),
        "rtf": round(elapsed / duration, 3) if duration else None,
        "settings": {**settings, "mode": "chunked", "max_chunk_s": max_chunk_s}, "n_chunks": len(chunks),
        "chunks": [[round(s / SR, 2), round(e / SR, 2)] for s, e in chunks],
        "text": " ".join(x["text"] for x in out), "segments": out,
        "dropped_segments": dropped,  # kept for inspection, not part of the transcript
    }
