"""Environment check: audio durations + faster-whisper on the GPU.

Usage: meeting check [--model large-v3] [--seconds 30]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from meeting_assistant import cuda_setup

import av
import ctranslate2
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

from meeting_assistant.paths import MODELS, ORIGINAL as DATA


def duration_s(path: Path) -> float:
    with av.open(str(path)) as c:
        return float(c.duration) / 1_000_000 if c.duration else 0.0


def run(model_name: str = "large-v3", seconds: int = 30) -> None:
    print("== Audio durations ==")
    mp3s = sorted(DATA.rglob("*.mp3"))
    total = 0.0
    for p in mp3s:
        d = duration_s(p)
        total += d
        print(f"  {d/60:6.1f} min  {p.relative_to(DATA)}")
    print(f"  {total/60:6.1f} min  TOTAL ({len(mp3s)} files)")

    print("\n== GPU ==")
    n = ctranslate2.get_cuda_device_count()
    print(f"  CUDA devices seen by CTranslate2: {n}")
    if n == 0:
        sys.exit("No CUDA device: check driver / DLLs.")

    print(f"\n== Loading {model_name} (float16, cuda) ==")
    t0 = time.perf_counter()
    model = WhisperModel(model_name, device="cuda", compute_type="float16", download_root=str(MODELS))
    print(f"  loaded in {time.perf_counter()-t0:.1f}s")

    sample = DATA / "Audio 2_BCBS239" / "BCBS239_DataGov.mp3"
    audio = decode_audio(str(sample), sampling_rate=16000)[: 16000 * seconds]
    t0 = time.perf_counter()
    segments, info = model.transcribe(audio, language="fr", beam_size=5)
    segments = list(segments)
    dt = time.perf_counter() - t0
    print(f"  transcribed {seconds}s of audio in {dt:.1f}s (RTF {dt/seconds:.2f})")
    for s in segments:
        print(f"  [{s.start:6.1f} -> {s.end:6.1f}] {s.text.strip()}")
