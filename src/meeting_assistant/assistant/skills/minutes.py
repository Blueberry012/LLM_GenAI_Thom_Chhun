"""Skill 5 - minutes: the meeting minutes, written by code from the state (no model call).

Validated items go in the minutes; items not yet validated are listed apart; rejected ones are left out.
Each part says whether it was said (quotes from the transcript, with timestamps) or generated.
"""
from __future__ import annotations

from meeting_assistant.assistant.state import MeetingState, clock

name = "minutes"
description = "Final minutes (Markdown) and the full timestamped transcript, from the validated state."
TITLES = {"decision": "Décisions", "action": "Actions", "open_question": "Questions ouvertes"}


def _span(state: MeetingState, ids: list[str]) -> str:
    start, end = state.span(ids)
    return f"{clock(start)}–{clock(end)}"


def _item(state: MeetingState, i) -> str:
    who = i.who or "non précisé"
    when = i.when or "non précisée"
    line = f"- **{i.id}** {i.what}"
    if i.type == "action":
        line += f" — responsable : {who} — échéance : {when}"
    return line + f"\n  - dit à {_span(state, i.segment_ids)} : « {i.quote} »"


def render(state: MeetingState) -> str:
    out = [f"# Compte rendu — {state.meeting_id}", "",
           "> Document produit en local par l'assistant. Les citations « … » viennent de la transcription "
           "automatique (ce qui a été dit, avec l'heure dans l'enregistrement). Le résumé, les reformulations "
           "et les définitions sont **générés** : ils doivent être relus.", ""]
    out += ["## Résumé (généré)", ""]
    out += [f"- {p['text']} ({_span(state, p['segment_ids'])})" for p in state.summary] or ["- (aucun)"]
    validated = [i for i in state.items if i.status == "validé"]
    pending = [i for i in state.items if i.status == "proposé"]
    for kind, title in TITLES.items():
        rows = [i for i in validated if i.type == kind]
        out += ["", f"## {title} (validées)", ""]
        out += [_item(state, i) for i in rows] or ["- (aucune)"]
    if pending:
        out += ["", "## À valider (proposé par l'assistant, pas encore relu)", ""]
        out += [_item(state, i) for i in pending]
    if state.enrichments:
        out += ["", "## Termes métier (définitions du glossaire, pas dites pendant l'échange)", ""]
        seen = set()
        for e in state.enrichments:
            if e.term not in seen:
                seen.add(e.term)
                out.append(f"- **{e.term}** ({_span(state, e.segment_ids)}) : {e.definition}")
    return "\n".join(out) + "\n"


def transcript(state: MeetingState) -> str:
    return "\n".join(f"[{clock(s.start)}] {s.text}" for s in state.segments) + "\n"


def run(state: MeetingState, rt) -> None:
    if rt.run_dir:
        (rt.run_dir / "minutes.md").write_text(render(state), encoding="utf-8")
        (rt.run_dir / "transcript.txt").write_text(transcript(state), encoding="utf-8")
    rt.tracer.record("skill_finished", skill=name, items=len(state.items),
                     validated=sum(i.status == "validé" for i in state.items))
