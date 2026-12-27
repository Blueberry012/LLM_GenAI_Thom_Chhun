"""`meeting run` and `meeting validate`."""
from __future__ import annotations

from pathlib import Path

from meeting_assistant.assistant.state import MeetingState, clock
from meeting_assistant.assistant.tracing import Tracer
from meeting_assistant.assistant.workflow import rewrite_minutes, run_meeting
from meeting_assistant.paths import ANNOTATIONS, DATASET, RESULTS, RUNS, read_json

PART = {"ep1_cartes": "EPISODE I", "ep2_productivite": "PARTIE II"}


def state_for(args) -> MeetingState:
    common = {"enrichment": args.enrichment, "llm": args.llm, "chunk_seconds": args.passage_seconds}
    if args.excerpt:
        ex = next((e for e in read_json(ANNOTATIONS)["excerpts"] if e["excerpt_id"] == args.excerpt), None)
        if ex is None:
            raise SystemExit(f"Extrait inconnu : {args.excerpt}")
        transcript = RESULTS / "transcription" / args.reuse / f"{args.excerpt}.json" if args.reuse else None
        if transcript and not transcript.exists():
            raise SystemExit(f"Pas de transcription enregistrée : {transcript}")
        return MeetingState(meeting_id=args.excerpt, audio=str(DATASET / ex["audio"]),
                            glossary=str(Path(args.glossary) if args.glossary else DATASET / ex["glossary"]),
                            part=PART.get(ex["recording_id"]), transcript=str(transcript) if transcript else None,
                            **common)
    if not args.glossary:
        raise SystemExit("Avec --audio, donne aussi --glossary (fichier JSON du glossaire).")
    return MeetingState(meeting_id=Path(args.audio).stem, audio=args.audio, glossary=args.glossary, **common)


def print_items(state: MeetingState) -> None:
    for i in state.items:
        who = f" | qui : {i.who}" if i.who else ""
        when = f" | quand : {i.when}" if i.when else ""
        print(f"  {i.id:4s} [{i.status}] {clock(i.start)} {i.what}{who}{when}")
        for n in i.notes:
            print(f"         note : {n}")


def run_command(args) -> int:
    state = state_for(args)
    run_dir = RUNS / (args.name or f"{state.meeting_id}_{state.enrichment}")
    print(f"Réunion {state.meeting_id} | enrichissement {state.enrichment} | modèle {state.llm} -> {run_dir}")
    state = run_meeting(state, run_dir)
    print(f"\nStatut : {state.status}" + (f" ({state.error})" if state.error else ""))
    if state.status == "échec":
        return 1
    t = state.timings
    print(f"Temps : transcription {t['asr_s']} s, modèle {t['llm_s']} s en {t['llm_calls']} appels")
    print(f"Résumé : {len(state.summary)} points | définitions ajoutées : {len(state.enrichments)} | "
          f"propositions refusées par les contrôles : {len(state.rejected)}")
    print("Éléments proposés :")
    print_items(state)
    print(f"\nCompte rendu : {run_dir / 'minutes.md'}\nPour valider : meeting validate {run_dir} --accept ... --reject ...")
    return 0


def validate_command(args) -> int:
    run_dir = Path(args.run_dir)
    state = MeetingState.load(run_dir / "state.json")
    ids = {i.id for i in state.items}
    accept = ids if args.accept == ["all"] else set(args.accept)
    unknown = (accept | set(args.reject)) - ids
    if unknown:
        print(f"Identifiants inconnus : {sorted(unknown)}. Existants : {sorted(ids)}")
        return 1
    for i in state.items:
        if i.id in accept:
            i.status = "validé"
        elif i.id in args.reject:
            i.status = "rejeté"
    state.save(run_dir / "state.json")
    Tracer(run_dir / "trace.jsonl").record("human_validation", accepted=sorted(accept),
                                           rejected=sorted(args.reject))
    state = rewrite_minutes(run_dir)
    print_items(state)
    print(f"Compte rendu réécrit : {run_dir / 'minutes.md'}")
    return 0
