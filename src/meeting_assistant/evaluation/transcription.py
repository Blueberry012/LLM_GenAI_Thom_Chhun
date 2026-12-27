"""Unadapted vs vocabulary-adapted transcription on the annotated excerpts.

Variants (all Whisper large-v3, same decoding settings, chunked transcription as in the application:
speech cut at silences into chunks of at most 25 s, each chunk transcribed on its own):
  baseline           no help
  prompt_glossary    prompt = domain glossary terms, glossary order, given to every chunk
  prompt_priority    prompt = domain glossary terms, known confusions / acronyms / names first
  hotwords_priority  same term list passed as faster-whisper `hotwords` (not run by default: in a first
                     whole-file run it dropped whole passages)
  llm_correction     baseline text corrected afterwards by the local LLM (see evaluation/correction.py)

The whole glossary of the recording's domain is used, never the terms of the excerpt itself.
Choose the variant on dev; report test.

First run (whole file in one call, Whisper reading its own previous output): the prompt helped on 7 of 8
excerpts but sent lcbft_2 into a loop repeating its first paragraph (83 % errors). Chunking fixes that.

Metrics per excerpt: error rate (WER), domain-term recall, invented terms, latency.
Outputs in results/transcription/: raw transcripts per variant, metrics.csv, summary.json.

Usage: meeting eval transcription [--variants baseline prompt_priority ...] [--split dev|test|all]
       meeting eval rescore        recompute the scores from the saved transcripts (no Whisper)
"""
from __future__ import annotations

import csv
import time

from meeting_assistant.align import normalize, wer_report
from meeting_assistant.glossary import find_terms, load_glossary
from meeting_assistant.paths import ANNOTATIONS, DATASET, RESULTS, read_json, write_json
from meeting_assistant.vocabulary import build_prompt, glossary_terms

OUT = RESULTS / "transcription"
VARIANTS = ["baseline", "prompt_glossary", "prompt_priority", "hotwords_priority"]
DEFAULT_VARIANTS = ["baseline", "prompt_glossary", "prompt_priority"]
ORDER = VARIANTS + ["llm_correction"]  # row order in metrics.csv
PART = {"ep1_cartes": "EPISODE I", "ep2_productivite": "PARTIE II"}  # one podcast glossary, two episodes


def term_scores(ref_terms: dict[str, int], hyp_terms: dict[str, int]) -> dict:
    expected = sum(ref_terms.values())
    found = sum(min(n, hyp_terms.get(t, 0)) for t, n in ref_terms.items())
    invented = sum(max(0, n - ref_terms.get(t, 0)) for t, n in hyp_terms.items())
    missed = sorted(t for t, n in ref_terms.items() if hyp_terms.get(t, 0) < n)
    return {"terms_expected": expected, "terms_found": found, "terms_invented": invented,
            "term_recall": round(found / expected, 4) if expected else None, "missed_terms": missed}


def excerpts(split: str = "all") -> list[dict]:
    return [e for e in read_json(ANNOTATIONS)["excerpts"] if split == "all" or e["split"] == split]


def excerpt_glossary(ex: dict) -> list[dict]:
    return load_glossary(DATASET / ex["glossary"], PART.get(ex["recording_id"]))


def score(ex: dict, hyp_text: str) -> tuple[dict, dict, dict]:
    """(error counts, term scores, terms found in the hypothesis) against the validated text."""
    ref_tok = normalize((DATASET / ex["text"]).read_text(encoding="utf-8"))
    hyp_tok = normalize(hyp_text)
    gloss = excerpt_glossary(ex)
    ref_terms, hyp_terms = find_terms(ref_tok, gloss), find_terms(hyp_tok, gloss)
    return wer_report(ref_tok, hyp_tok), term_scores(ref_terms, hyp_terms), hyp_terms


def make_row(variant: str, ex: dict, duration_s: float, seconds: float, w: dict, ts: dict,
             prompt_terms: int = 0) -> dict:
    return {"variant": variant, "excerpt_id": ex["excerpt_id"], "split": ex["split"],
            "duration_s": duration_s, "seconds": round(seconds, 1), "rtf": round(seconds / duration_s, 3),
            "prompt_terms": prompt_terms, **w,
            **{k: v for k, v in ts.items() if k != "missed_terms"},
            "missed_terms": "; ".join(ts["missed_terms"])}


def print_row(prefix: str, row: dict) -> None:
    print(f"{prefix} {row['variant']:18s} {row['excerpt_id']:20s} {row['split']:4s} "
          f"WER {row['wer']:6.1%}  termes {row['terms_found']:2d}/{row['terms_expected']:<2d} "
          f"inventés {row['terms_invented']}  {row['seconds']:5.1f}s", flush=True)


def _adaptation(variant: str, ex: dict, count_tokens) -> dict:
    if variant == "baseline":
        return {}
    order = "glossary" if variant == "prompt_glossary" else "priority"
    terms = glossary_terms(DATASET / ex["glossary"], PART.get(ex["recording_id"]), order)
    prompt, kept = build_prompt(terms, count_tokens)
    if variant.startswith("hotwords"):
        return {"hotwords": ", ".join(kept), "n_terms": len(kept)}
    return {"initial_prompt": prompt, "n_terms": len(kept)}


def run(variants: list[str] | None = None, split: str = "all", model_name: str = "large-v3") -> int:
    from meeting_assistant.asr import load_model, transcribe_chunked

    variants = variants or DEFAULT_VARIANTS
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        print(f"Versions inconnues : {unknown}. Choix : {VARIANTS} (llm_correction : `meeting eval correction`).")
        return 1
    exs = excerpts(split)
    model = load_model(model_name)
    count_tokens = lambda s: len(model.hf_tokenizer.encode(s, add_special_tokens=False).ids)  # noqa: E731

    rows = []
    total, done, started = len(variants) * len(exs), 0, time.perf_counter()
    print(f"{total} transcriptions à faire ({len(variants)} versions × {len(exs)} extraits)", flush=True)
    for variant in variants:
        for ex in exs:
            adapt = _adaptation(variant, ex, count_tokens)
            t0 = time.perf_counter()
            result = transcribe_chunked(model, DATASET / ex["audio"],
                                        initial_prompt=adapt.get("initial_prompt"), hotwords=adapt.get("hotwords"))
            wall = time.perf_counter() - t0

            w, ts, hyp_terms = score(ex, result["text"])
            result.update(excerpt_id=ex["excerpt_id"], variant=variant, adaptation=adapt, seconds=round(wall, 1),
                          hyp_terms=hyp_terms, **ts)
            write_json(OUT / variant / f"{ex['excerpt_id']}.json", result)
            row = make_row(variant, ex, result["duration_s"], wall, w, ts, adapt.get("n_terms", 0))
            rows.append(row)
            done += 1
            left = (time.perf_counter() - started) / done * (total - done)
            print_row(f"[{done:2d}/{total}] reste ~{left / 60:4.1f} min |", row)

    save(rows)
    return 0


def rescore() -> int:
    """Recompute every score from the transcripts already saved (after a change in the term counting)."""
    rows = []
    for ex in excerpts():
        for variant in ORDER:
            path = OUT / variant / f"{ex['excerpt_id']}.json"
            if not path.exists():
                continue
            result = read_json(path)
            w, ts, hyp_terms = score(ex, result["text"])
            result.update(hyp_terms=hyp_terms, **ts)
            write_json(path, result)
            seconds = result.get("seconds") or result["elapsed_s"]
            rows.append(make_row(variant, ex, result["duration_s"], seconds, w, ts,
                                 result.get("adaptation", {}).get("n_terms", 0)))
    if not rows:
        print("Aucune transcription enregistrée : lance d'abord `meeting eval transcription`.")
        return 1
    print(f"{len(rows)} transcriptions re-notées.")
    save(rows)
    return 0


def summarize(rows: list[dict]) -> dict:
    """Micro-averages per variant and split (errors / reference words, found / expected terms)."""
    out: dict = {}
    for r in rows:
        for split in (r["split"], "all"):
            s = out.setdefault(r["variant"], {}).setdefault(split, {
                "excerpts": 0, "ref_words": 0, "errors": 0, "terms_expected": 0, "terms_found": 0,
                "terms_invented": 0, "audio_s": 0.0, "seconds": 0.0})
            s["excerpts"] += 1
            s["ref_words"] += r["ref_words"]
            s["errors"] += r["substitutions"] + r["deletions"] + r["insertions"]
            for k in ("terms_expected", "terms_found", "terms_invented"):
                s[k] += r[k]
            s["audio_s"] += r["duration_s"]
            s["seconds"] += r["seconds"]
    for splits in out.values():
        for s in splits.values():
            s["wer"] = round(s["errors"] / s["ref_words"], 4)
            s["term_recall"] = round(s["terms_found"] / s["terms_expected"], 4)
            s["rtf"] = round(s["seconds"] / s["audio_s"], 3)
    return out


def save(rows: list[dict]) -> None:
    """Merge rows into metrics.csv (a re-run replaces the same variant / excerpt), rewrite summary.json."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "metrics.csv"
    old = []
    if path.exists():  # keep rows of variants / excerpts not re-run this time
        with path.open(encoding="utf-8") as f:
            done = {(r["variant"], r["excerpt_id"]) for r in rows}
            old = [r for r in csv.DictReader(f) if (r["variant"], r["excerpt_id"]) not in done]
            num = {"duration_s", "seconds", "rtf", "wer"}
            for r in old:
                for k, v in r.items():
                    if k in num:
                        r[k] = float(v)
                    elif k not in {"variant", "excerpt_id", "split", "missed_terms", "term_recall"}:
                        r[k] = int(v)
    all_rows = sorted(old + rows, key=lambda r: (ORDER.index(r["variant"]) if r["variant"] in ORDER else 99,
                                                 r["split"], r["excerpt_id"]))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    summary = summarize(all_rows)
    write_json(OUT / "summary.json", summary)
    print("\n=== Résumé (micro-moyennes) ===")
    for variant, splits in summary.items():
        for split in ("dev", "test"):
            if split in splits:
                s = splits[split]
                print(f"{variant:18s} {split:4s} WER {s['wer']:6.1%}  termes {s['term_recall']:6.1%} "
                      f"({s['terms_found']}/{s['terms_expected']})  inventés {s['terms_invented']:2d}  RTF {s['rtf']}")
