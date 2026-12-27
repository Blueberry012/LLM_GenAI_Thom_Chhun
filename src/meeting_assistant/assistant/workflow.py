"""The assistant's workflow graph.

    check_input -> transcribe -> enrich -> summarize -> extract -> next_passage -+-> enrich (more passages)
                                                                                  +-> write_minutes -> done
    any failure -> failed (the state saved so far is kept)     no speech -> no_speech

After each node the state is saved to runs/<run>/state.json and the trace gets one line per event,
so a run can be inspected step by step. Minutes are rewritten after a person validates the items
(`meeting validate`, or the Streamlit app).
"""
from __future__ import annotations

import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from meeting_assistant.assistant.graph import Edge, WorkflowGraph
from meeting_assistant.assistant.skills import SKILLS
from meeting_assistant.assistant.state import ENRICHMENT_MODES, MeetingState
from meeting_assistant.assistant.tracing import Tracer
from meeting_assistant.glossary import load_glossary
from meeting_assistant.llm import LLMError, chat_json, check_server

MAX_LLM_CALLS = 200  # budget per run


@dataclass
class Runtime:
    tracer: Tracer
    glossary: list[dict]
    llm: Callable | None = None          # (system, user, schema) -> (answer, info); None = local Ollama
    run_dir: Path | None = None
    whisper_model: str = "large-v3"
    _whisper: object = field(default=None, repr=False)

    def whisper(self):
        if self._whisper is None:
            from meeting_assistant.asr import load_model
            self._whisper = load_model(self.whisper_model)
        return self._whisper

    def checkpoint(self, state: MeetingState) -> None:
        if self.run_dir:
            state.save(self.run_dir / "state.json")

    def ask(self, skill: str, system: str, user: str, schema: dict, state: MeetingState) -> dict:
        """Model call with budget, timing and trace (sizes only, the text stays in the state)."""
        if state.timings["llm_calls"] >= MAX_LLM_CALLS:
            raise LLMError(f"budget de {MAX_LLM_CALLS} appels au modèle dépassé")
        state.timings["llm_calls"] += 1
        t0 = time.perf_counter()
        call = self.llm or (lambda s, u, sc: chat_json(s, u, sc, model=state.llm))
        try:
            answer, info = call(system, user, schema)
        except LLMError as e:
            self.tracer.record("llm_call", skill=skill, ok=False, error=str(e)[:300])
            raise
        seconds = time.perf_counter() - t0
        state.timings["llm_s"] = round(state.timings["llm_s"] + seconds, 2)
        self.tracer.record("llm_call", skill=skill, ok=True, chunk=state.current_chunk, seconds=round(seconds, 2),
                           prompt_chars=len(system) + len(user), attempts=info.get("attempts"),
                           prompt_tokens=info.get("prompt_tokens"), answer_tokens=info.get("answer_tokens"))
        if not isinstance(answer, dict):
            raise LLMError("réponse du modèle qui n'est pas un objet JSON")
        return answer


# --- nodes --------------------------------------------------------------------------------------------------
def check_input(state: MeetingState, rt: Runtime) -> MeetingState:
    problems = []
    if not (state.transcript and Path(state.transcript).exists()) and not (state.audio and Path(state.audio).exists()):
        problems.append("ni audio ni transcription trouvés")
    if state.enrichment not in ENRICHMENT_MODES:
        problems.append(f"mode d'enrichissement inconnu : {state.enrichment}")
    if not rt.glossary:
        problems.append("glossaire vide ou introuvable")
    if not problems and rt.llm is None:
        try:
            check_server(state.llm)
        except LLMError as e:
            problems.append(str(e))
    state.error = " ; ".join(problems)
    rt.tracer.record("input_checked", ok=not problems, problems=problems, enrichment=state.enrichment,
                     glossary_terms=len(rt.glossary))
    return state


def _skill(name: str):
    def node(state: MeetingState, rt: Runtime) -> MeetingState:
        try:
            SKILLS[name].run(state, rt)
        except (LLMError, OSError, KeyError, ValueError) as e:
            state.error = f"{name} : {e}"
            rt.tracer.record("skill_failed", skill=name, error_type=type(e).__name__, error=str(e)[:300])
        return state
    node.__name__ = name
    return node


def next_passage(state: MeetingState, rt: Runtime) -> MeetingState:
    state.current_chunk += 1
    return state


def done(state: MeetingState, rt: Runtime) -> MeetingState:
    state.status = "à valider" if any(i.status == "proposé" for i in state.items) else "terminé"
    return state


def no_speech(state: MeetingState, rt: Runtime) -> MeetingState:
    state.status = "aucune parole"
    return state


def failed(state: MeetingState, rt: Runtime) -> MeetingState:
    state.status = "échec"
    return state


def build_graph() -> WorkflowGraph:
    ok = lambda s: not s.error  # noqa: E731
    ko = lambda s: bool(s.error)  # noqa: E731
    nodes = {"check_input": check_input, "transcribe": _skill("transcribe"), "enrich": _skill("enrich"),
             "summarize": _skill("summarize"), "extract": _skill("extract"), "next_passage": next_passage,
             "write_minutes": _skill("minutes"), "done": done, "no_speech": no_speech, "failed": failed}
    edges = [
        Edge("check_input", "transcribe", "input_ok", ok),
        Edge("check_input", "failed", "input_invalid", ko),
        Edge("transcribe", "enrich", "speech_found", lambda s: ok(s) and bool(s.segments)),
        Edge("transcribe", "no_speech", "no_speech", lambda s: ok(s) and not s.segments),
        Edge("transcribe", "failed", "transcription_failed", ko),
        Edge("enrich", "summarize", "enriched", ok),
        Edge("enrich", "failed", "lookup_failed", ko),
        Edge("summarize", "extract", "summary_updated", ok),
        Edge("summarize", "failed", "model_failed", ko),
        Edge("extract", "next_passage", "items_checked", ok),
        Edge("extract", "failed", "model_failed", ko),
        Edge("next_passage", "enrich", "more_passages", lambda s: s.current_chunk < len(s.chunks)),
        Edge("next_passage", "write_minutes", "all_passages_done", lambda s: s.current_chunk >= len(s.chunks)),
        Edge("write_minutes", "done", "minutes_written", ok),
        Edge("write_minutes", "failed", "write_failed", ko),
    ]
    return WorkflowGraph(nodes, edges, terminal={"done", "no_speech", "failed"})


def run_meeting(state: MeetingState, run_dir: Path | None, llm: Callable | None = None,
                whisper_model: str = "large-v3", log=print) -> MeetingState:
    if run_dir and run_dir.exists():
        shutil.rmtree(run_dir)  # a run folder always describes one single run
    tracer = Tracer(run_dir / "trace.jsonl" if run_dir else None)
    glossary = load_glossary(Path(state.glossary), state.part) if Path(state.glossary).exists() else []
    rt = Runtime(tracer=tracer, glossary=glossary, llm=llm, run_dir=run_dir, whisper_model=whisper_model)
    original = tracer.record

    def record(event, **details):  # show progress in the terminal too
        original(event, **details)
        if event == "node_started" and details["node"] in ("enrich",):
            log(f"  passage {state.current_chunk + 1}/{len(state.chunks)}")
        elif event in ("skill_finished", "skill_failed", "input_checked"):
            log(f"    {event} {details.get('skill', '')} "
                + " ".join(f"{k}={v}" for k, v in details.items() if k not in ("skill", "time", "event")))
    tracer.record = record
    tracer.record("run_started", meeting_id=state.meeting_id, enrichment=state.enrichment, llm=state.llm)
    started = time.perf_counter()
    state = build_graph().run("check_input", state, rt, max_steps=10_000)
    tracer.record("run_finished", status=state.status, error=state.error or None,
                  seconds=round(time.perf_counter() - started, 1), **state.timings)
    rt.checkpoint(state)
    return state


def rewrite_minutes(run_dir: Path) -> MeetingState:
    """After validation: rewrite minutes.md from the saved state."""
    state = MeetingState.load(run_dir / "state.json")
    rt = Runtime(tracer=Tracer(run_dir / "trace.jsonl"), glossary=[], run_dir=run_dir)
    SKILLS["minutes"].run(state, rt)
    done(state, rt)
    rt.checkpoint(state)
    return state
