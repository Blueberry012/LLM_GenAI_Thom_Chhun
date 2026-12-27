"""All project paths in one place."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

ORIGINAL = DATA / "original"            # source files as received (mp3, PDF, DOCX) — never modified

DATASET = DATA / "dataset"              # the evaluation dataset
AUDIO = DATASET / "audio"               # excerpt clips (.wav)
TEXTS = DATASET / "texts"               # verbatim reference texts, validated by listening (.txt)
GLOSSARIES = DATASET / "glossaries"     # business glossaries (.json)
ANNOTATIONS = DATASET / "annotations.json"

WORK = DATA / "work"                    # intermediate files, rebuilt by the scripts (except reviews)
PDF_REFS = WORK / "pdf_references"      # cleaned PDF transcripts
ALIGNED = WORK / "alignments"           # PDF paragraphs with timestamps
WHISPER_FULL = WORK / "whisper_transcripts"  # Whisper on the full recordings
REVIEWS = WORK / "reviews"              # human review files (precious: not rebuilt)
MANIFEST = WORK / "manifest.json"
PROPOSED = WORK / "excerpts_proposed.json"

MODELS = ROOT / "models"
RESULTS = ROOT / "results"              # evaluation outputs
RUNS = ROOT / "runs"                    # one folder per meeting processed by the assistant


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
