"""Check each PDF transcript against the audio and give its paragraphs timestamps.

Needs data/work/whisper_transcripts/<id>.json (meeting data transcribe).
Output: data/work/alignments/<id>.json + a summary table on stdout.
"""
from __future__ import annotations


from meeting_assistant.align import align
from meeting_assistant.paths import ALIGNED, MANIFEST, PDF_REFS, WHISPER_FULL, read_json, write_json


def fmt(t: float) -> str:
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def run() -> None:
    manifest = read_json(MANIFEST)
    for rid, entry in manifest.items():
        hyp_path = WHISPER_FULL / f"{rid}.json"
        if not hyp_path.exists():
            print(f"{rid}: pas encore transcrit")
            continue
        ref = read_json(PDF_REFS / f"{rid}.json")
        hyp = read_json(hyp_path)
        res = align(ref["turns"], hyp["segments"])
        res.update(recording_id=rid, audio=entry["audio"], duration_s=hyp["duration_s"])
        write_json(ALIGNED / f"{rid}.json", res)

        w = res["wer"]
        print(f"\n=== {rid}: WER {w['wer']:.1%}  (sub {w['substitutions']}, del {w['deletions']}, "
              f"ins {w['insertions']}, {w['ref_words']} mots réf.)")
        low = [t for t in res["turns"] if t["match_ratio"] < 0.6]
        print(f"  paragraphes peu alignés (<60 %) : {len(low)}/{len(res['turns'])}")
        for g in res["mismatches"]:
            print(f"  [{fmt(g['start'])}-{fmt(g['end'])}] {g['kind']} ({g['n_words']} mots) : {g['text'][:110]}")
