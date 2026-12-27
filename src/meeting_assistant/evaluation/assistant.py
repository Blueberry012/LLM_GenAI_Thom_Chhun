"""Assistant evaluation: item extraction and glossary enrichment, none vs systematic vs selective.

The workflow runs on every excerpt of the split, from the saved baseline Whisper transcript (only the
local LLM runs, so the modes are compared on the same text). Per run:

  extraction (excerpts with annotated items: bcbs239_1 dev, bcbs239_2 test)
    found / expected   annotated items whose time span overlaps a proposed item (2 s tolerance)
    wrong              proposed items matching no annotated item (items marked optional are not counted)
    type_ok            matched items with the right type (decision / action / open question)
    invented_who_when  proposed items with a person or a deadline (none is said in these meetings)
  enrichment
    definitions        definitions attached; distinct_terms; repeats = definitions of a term already defined
    coverage           distinct terms defined / distinct glossary terms (with a definition) said
    summary_leaks      glossary terms in the summary that are not in the transcript (help taken as said)
  cost                 model calls, prompt tokens, model seconds

Outputs in results/assistant/: runs/<excerpt>_<mode>/ (state, trace, minutes), metrics.csv, summary.json.
Usage: meeting eval assistant [--split dev|test|all] [--modes none systematic selective] [--llm qwen3:4b]
"""
from __future__ import annotations

import csv
import json
import time

from meeting_assistant.align import normalize
from meeting_assistant.assistant.state import MeetingState
from meeting_assistant.assistant.skills.enrich import definitions, lookup
from meeting_assistant.assistant.workflow import run_meeting
from meeting_assistant.evaluation.transcription import OUT as TRANSCRIPTS, PART, excerpts
from meeting_assistant.glossary import find_terms, load_glossary
from meeting_assistant.llm import DEFAULT_MODEL, LLMError, check_server
from meeting_assistant.paths import ANNOTATIONS, DATASET, RESULTS, read_json, write_json

OUT = RESULTS / "assistant"
MODES = ["none", "systematic", "selective"]
TOLERANCE_S = 2.0


def gold_items() -> dict[str, list[dict]]:
    return {m["excerpt_id"]: m["items"] for m in read_json(ANNOTATIONS).get("meeting_actions", [])}


def match(pred: list[dict], gold: list[dict], tol: float = TOLERANCE_S) -> dict:
    """Greedy one-to-one matching on time overlap; required gold items are matched first."""
    def overlap(p, g):
        return min(p["end"], g["clip_end"] + tol) - max(p["start"], g["clip_start"] - tol)
    free = list(range(len(pred)))
    pairs = []
    for g in sorted(gold, key=lambda g: g.get("optional", False)):
        best = max(free, key=lambda i: overlap(pred[i], g), default=None)
        if best is not None and overlap(pred[best], g) > 0:
            pairs.append((pred[best], g))
            free.remove(best)
    required = [g for g in gold if not g.get("optional")]
    found = [(p, g) for p, g in pairs if not g.get("optional")]
    return {"expected": len(required), "found": len(found), "wrong": len(free),
            "optional_matched": len(pairs) - len(found), "type_ok": sum(p["type"] == g["type"] for p, g in found),
            "missed": [g["id"] for g in required if all(g is not x for _, x in found)],
            "pairs": [(p["id"], g["id"]) for p, g in pairs]}


def enrichment_scores(state: MeetingState, glossary: list[dict]) -> dict:
    defs = definitions(glossary)
    said = {t for t in lookup(state.segments, glossary) if " ".join(normalize(t)) in defs}
    terms = [e.term for e in state.enrichments]
    transcript = find_terms(normalize(" ".join(s.text for s in state.segments)), glossary)
    summary = find_terms(normalize(" ".join(p["text"] for p in state.summary)), glossary)
    return {"definitions": len(terms), "distinct_terms": len(set(terms)), "repeats": len(terms) - len(set(terms)),
            "coverage": round(len(set(terms)) / len(said), 3) if said else None,
            "summary_leaks": sorted(t for t in summary if t not in transcript)}


def cost(run_dir) -> dict:
    calls = [json.loads(line) for line in (run_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    calls = [c for c in calls if c["event"] == "llm_call" and c.get("ok")]
    return {"llm_calls": len(calls), "prompt_tokens": sum(c.get("prompt_tokens") or 0 for c in calls),
            "answer_tokens": sum(c.get("answer_tokens") or 0 for c in calls),
            "llm_s": round(sum(c["seconds"] for c in calls), 1)}


def run(split: str = "dev", modes: list[str] | None = None, llm: str = DEFAULT_MODEL) -> int:
    modes = modes or MODES
    try:
        check_server(llm)
    except LLMError as e:
        print(e)
        return 1
    gold = gold_items()
    exs = excerpts(split)
    rows, total, started = [], len(exs) * len(modes), time.perf_counter()
    print(f"{total} passages de l'assistant ({len(modes)} modes × {len(exs)} extraits), modèle {llm}", flush=True)
    for mode in modes:
        for ex in exs:
            eid = ex["excerpt_id"]
            transcript = TRANSCRIPTS / "baseline" / f"{eid}.json"
            if not transcript.exists():
                print(f"Pas de transcription de base pour {eid} : lance `meeting eval transcription --variants baseline`")
                return 1
            state = MeetingState(meeting_id=eid, glossary=str(DATASET / ex["glossary"]), part=PART.get(ex["recording_id"]),
                                 transcript=str(transcript), enrichment=mode, llm=llm)
            run_dir = OUT / "runs" / f"{eid}_{mode}"
            state = run_meeting(state, run_dir, log=lambda *_: None)
            glossary = load_glossary(DATASET / ex["glossary"], PART.get(ex["recording_id"]))
            items = [{"id": i.id, "type": i.type, "start": i.start, "end": i.end} for i in state.items]
            row = {"mode": mode, "excerpt_id": eid, "split": ex["split"], "status": state.status,
                   "items": len(items), "invented_who_when": sum(bool(i.who or i.when) for i in state.items),
                   "rejected_by_checks": len(state.rejected), "summary_points": len(state.summary)}
            if eid in gold:
                m = match(items, gold[eid])
                row.update({k: m[k] for k in ("expected", "found", "wrong", "optional_matched", "type_ok")},
                           missed="; ".join(m["missed"]))
            e = enrichment_scores(state, glossary)
            row.update({k: v for k, v in e.items() if k != "summary_leaks"}, summary_leaks="; ".join(e["summary_leaks"]))
            row.update(cost(run_dir))
            rows.append(row)
            left = (time.perf_counter() - started) / len(rows) * (total - len(rows))
            score = f"trouvés {row['found']}/{row['expected']} faux {row['wrong']}" if "found" in row else "(pas d'annotation)"
            print(f"[{len(rows):2d}/{total}] reste ~{left / 60:4.1f} min | {mode:10s} {eid:20s} {state.status:10s} "
                  f"{row['items']:2d} éléments {score} | définitions {row['definitions']} | {row['llm_s']:5.1f}s",
                  flush=True)
    save(rows)
    return 0


NUM = ("items", "invented_who_when", "rejected_by_checks", "expected", "found", "wrong", "optional_matched",
       "type_ok", "definitions", "distinct_terms", "repeats", "llm_calls", "prompt_tokens", "answer_tokens", "llm_s")


def summarize(rows: list[dict]) -> dict:
    out: dict = {}
    for r in rows:
        for split in (r["split"], "all"):
            s = out.setdefault(r["mode"], {}).setdefault(split, {k: 0 for k in NUM} | {"runs": 0, "leaks": 0})
            s["runs"] += 1
            s["leaks"] += len([x for x in str(r.get("summary_leaks") or "").split("; ") if x])
            for k in NUM:
                s[k] += float(r.get(k) or 0)
    for splits in out.values():
        for s in splits.values():
            s["recall"] = round(s["found"] / s["expected"], 3) if s["expected"] else None
            counted = s["found"] + s["wrong"]
            s["precision"] = round(s["found"] / counted, 3) if counted else None
    return out


def save(rows: list[dict]) -> None:
    path = OUT / "metrics.csv"
    old = []
    if path.exists():
        with path.open(encoding="utf-8") as f:
            done = {(r["mode"], r["excerpt_id"]) for r in rows}
            old = [r for r in csv.DictReader(f) if (r["mode"], r["excerpt_id"]) not in done]
    all_rows = sorted(old + rows, key=lambda r: (MODES.index(r["mode"]), r["split"], r["excerpt_id"]))
    keys = list(dict.fromkeys(k for r in all_rows for k in r))
    OUT.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(all_rows)
    summary = summarize(all_rows)
    write_json(OUT / "summary.json", summary)
    print("\n=== Résumé ===")
    for mode, splits in summary.items():
        for split in ("dev", "test"):
            if split in splits:
                s = splits[split]
                print(f"{mode:10s} {split:4s} actions trouvées {int(s['found'])}/{int(s['expected'])} "
                      f"faux {int(s['wrong'])} (précision {s['precision']}) | qui/quand inventés {int(s['invented_who_when'])} "
                      f"| définitions {int(s['definitions'])} (répétées {int(s['repeats'])}) "
                      f"| fuites résumé {s['leaks']} | {int(s['prompt_tokens'])} tokens, {s['llm_s']:.0f}s")
