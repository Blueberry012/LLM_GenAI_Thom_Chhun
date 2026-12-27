"""Assistant workflow with a fake model: routing, checks, enrichment modes, minutes. No GPU, no Ollama."""
import json

import pytest

from meeting_assistant.assistant.checks import check_item, check_summary, support
from meeting_assistant.assistant.skills import enrich
from meeting_assistant.assistant.skills.transcribe import make_chunks
from meeting_assistant.assistant.state import MeetingState, Segment
from meeting_assistant.assistant.workflow import Runtime, run_meeting
from meeting_assistant.assistant.tracing import Tracer
from meeting_assistant.llm import LLMError

SEGMENTS = [
    {"start": 0.0, "end": 5.0, "text": "Bonjour à tous, on parle du KYC aujourd'hui."},
    {"start": 5.0, "end": 12.0, "text": "Je propose de structurer le plan autour de deux priorités."},
    {"start": 100.0, "end": 108.0, "text": "Marie mettra à jour le dictionnaire de données avant juin."},
    {"start": 108.0, "end": 115.0, "text": "Le KYC reste à revoir, qui s'en charge ?"},
]
GLOSSARY = [
    {"term": "KYC", "kind": "definition", "definition": "Connaissance du client.", "category": "Acronymes", "part": None},
    {"term": "Dictionnaire de données", "kind": "definition", "definition": "Référentiel des données.",
     "category": "Doc", "part": None},
]


def make_state(tmp_path, enrichment="selective") -> MeetingState:
    (tmp_path / "t.json").write_text(json.dumps({"segments": SEGMENTS, "elapsed_s": 2.0}), encoding="utf-8")
    (tmp_path / "g.json").write_text(json.dumps(GLOSSARY), encoding="utf-8")
    return MeetingState(meeting_id="m", glossary=str(tmp_path / "g.json"), transcript=str(tmp_path / "t.json"),
                        enrichment=enrichment, chunk_seconds=60)


class FakeLLM:
    """Answers by skill (recognised from the system prompt); records the prompts it received."""
    def __init__(self, items_by_call=None, fail=False):
        self.items = list(items_by_call or [])
        self.fail, self.prompts = fail, []

    def __call__(self, system, user, schema):
        self.prompts.append(user)
        if self.fail:
            raise LLMError("serveur arrêté")
        if "résumé" in system:
            return {"points": [{"text": "On parle du KYC.", "segments": ["S001"]},
                               {"text": "Point sans source.", "segments": ["S999"]}]}, {}
        return {"items": self.items.pop(0) if self.items else []}, {}


def test_full_run_routes_through_every_passage(tmp_path):
    llm = FakeLLM([[{"type": "decision", "what": "Structurer le plan", "who": None, "when": None,
                     "quote": "Je propose de structurer le plan autour de deux priorités", "segments": ["S002"]}],
                   [{"type": "action", "what": "Mettre à jour le dictionnaire", "who": "Marie", "when": "avant juin",
                     "quote": "Marie mettra à jour le dictionnaire de données avant juin", "segments": ["S003"]},
                    {"type": "action", "what": "Revoir le KYC", "who": "Paul", "when": "lundi",
                     "quote": "Le KYC reste à revoir", "segments": ["S004"]}]])
    state = run_meeting(make_state(tmp_path), tmp_path / "run", llm=llm, log=lambda *_: None)
    assert state.status == "à valider" and len(state.chunks) == 2
    assert state.visited_nodes == ["check_input", "transcribe", "enrich", "summarize", "extract", "next_passage",
                                   "enrich", "summarize", "extract", "next_passage", "write_minutes", "done"]
    d1, a1, a2 = state.items
    assert (d1.id, d1.start, d1.end) == ("D1", 5.0, 12.0)            # timestamps from the segments
    assert (a1.who, a1.when) == ("Marie", "avant juin")                # said: kept
    assert (a2.who, a2.when) == (None, None) and len(a2.notes) == 2    # not said: removed
    assert state.summary == [{"text": "On parle du KYC.", "segment_ids": ["S001"]}]
    assert [r["reason"] for r in state.rejected] == ["aucun segment valide cité"] * 2
    events = [json.loads(line)["event"] for line in (tmp_path / "run" / "trace.jsonl").read_text("utf-8").splitlines()]
    assert events[0] == "run_started" and events[-1] == "run_finished" and events.count("llm_call") == 4
    minutes = (tmp_path / "run" / "minutes.md").read_text("utf-8")
    assert "À valider" in minutes and "pas dites pendant l'échange" in minutes


def test_model_failure_stops_without_inventing(tmp_path):
    state = run_meeting(make_state(tmp_path), tmp_path / "run", llm=FakeLLM(fail=True), log=lambda *_: None)
    assert state.status == "échec" and "serveur arrêté" in state.error
    assert state.items == [] and len(state.segments) == 4               # the transcript is kept


def test_missing_input_fails_before_any_model_call(tmp_path):
    state = make_state(tmp_path)
    state.transcript = str(tmp_path / "absent.json")
    llm = FakeLLM()
    state = run_meeting(state, None, llm=llm, log=lambda *_: None)
    assert state.status == "échec" and llm.prompts == []


@pytest.mark.parametrize("mode,expected", [("none", []), ("systematic", ["KYC", "Dictionnaire de données", "KYC"]),
                                           ("selective", ["KYC", "Dictionnaire de données"])])
def test_enrichment_modes(tmp_path, mode, expected):
    state = run_meeting(make_state(tmp_path, mode), None, llm=FakeLLM(), log=lambda *_: None)
    assert [e.term for e in state.enrichments] == expected


def test_definitions_reach_the_model_as_glossary_help(tmp_path):
    llm = FakeLLM()
    run_meeting(make_state(tmp_path, "selective"), None, llm=llm, log=lambda *_: None)
    assert "DÉFINITIONS DU GLOSSAIRE" in llm.prompts[0] and "Connaissance du client" in llm.prompts[0]


def _state_with_one_chunk() -> MeetingState:
    s = MeetingState(meeting_id="m", glossary="")
    s.segments = [Segment(f"S00{i}", float(i * 5), float(i * 5 + 5), seg["text"]) for i, seg in enumerate(SEGMENTS, 1)]
    s.chunks = [[x.id for x in s.segments]]
    return s


def test_item_with_invented_quote_is_refused():
    item, reason = check_item({"type": "action", "what": "x", "quote": "Nous allons tout migrer vers le cloud",
                               "segments": ["S001"]}, _state_with_one_chunk(), 0)
    assert item is None and reason == "citation introuvable dans le passage"


def test_wrong_segment_ids_are_fixed_from_the_quote():
    item, _ = check_item({"type": "action", "what": "x", "quote": "Le KYC reste à revoir", "segments": ["S001"]},
                         _state_with_one_chunk(), 0)
    assert item.segment_ids == ["S004"] and item.start == 20.0


def test_duplicates_and_unknown_types_are_refused():
    s = _state_with_one_chunk()
    raw = {"type": "action", "what": "Revoir le KYC", "quote": "Le KYC reste à revoir", "segments": ["S004"]}
    first, _ = check_item(raw, s, 0)
    first.id = "A1"
    s.items.append(first)
    assert check_item(raw, s, 0) == (None, "doublon de A1")
    assert check_item({**raw, "type": "open_question", "what": "Qui revoit le KYC ?"}, s, 0) == (None, "doublon de A1")
    assert check_item({**raw, "type": "idée"}, s, 0)[1].startswith("type inconnu")


def test_segment_marks_copied_by_the_model_are_removed():
    item, _ = check_item({"type": "action", "what": "x", "quote": "[S004 00:20] Le KYC reste à revoir",
                          "segments": ["S004"]}, _state_with_one_chunk(), 0)
    assert item.quote == "Le KYC reste à revoir"


def test_quote_support_ignores_case_and_punctuation():
    assert support("le kyc reste à revoir", "Le KYC reste à revoir, qui s'en charge ?") == 1.0
    assert support("tout autre chose", "Le KYC reste à revoir") < 0.5


def test_summary_needs_known_segments():
    s = _state_with_one_chunk()
    kept, refused = check_summary([{"text": "ok", "segments": ["S001", "S999"]}, {"text": "", "segments": ["S001"]}], s)
    assert kept == [{"text": "ok", "segment_ids": ["S001"]}] and refused[0]["reason"] == "texte vide"


def test_passages_are_cut_by_duration():
    segs = [Segment(f"S{i}", t, t + 10, "x") for i, t in enumerate([0, 10, 50, 85, 90])]
    assert make_chunks(segs, 60) == [["S0", "S1", "S2"], ["S3", "S4"]]


def test_glossary_lookup_tool_returns_segments_per_term():
    segs = [Segment("S1", 0, 1, "le KYC"), Segment("S2", 1, 2, "encore le KYC et le dictionnaire de données")]
    assert enrich.lookup(segs, GLOSSARY) == {"KYC": ["S1", "S2"], "Dictionnaire de données": ["S2"]}


def test_state_round_trip(tmp_path):
    s = _state_with_one_chunk()
    item, _ = check_item({"type": "open_question", "what": "Qui ?", "quote": "qui s'en charge", "segments": ["S004"]}, s, 0)
    s.items.append(item)
    s.save(tmp_path / "state.json")
    assert MeetingState.load(tmp_path / "state.json") == s


def test_runtime_budget(tmp_path):
    from meeting_assistant.assistant import workflow
    s = _state_with_one_chunk()
    s.timings["llm_calls"] = workflow.MAX_LLM_CALLS
    rt = Runtime(tracer=Tracer(None), glossary=GLOSSARY, llm=FakeLLM())
    with pytest.raises(LLMError):
        rt.ask("extract", "sys", "user", {}, s)


def test_matching_against_annotated_items():
    from meeting_assistant.evaluation.assistant import match
    gold = [{"id": "A1", "type": "action", "clip_start": 0, "clip_end": 10},
            {"id": "A2", "type": "action", "clip_start": 20, "clip_end": 30},
            {"id": "O1", "type": "action", "clip_start": 40, "clip_end": 50, "optional": True}]
    pred = [{"id": "D1", "type": "decision", "start": 1, "end": 5},     # found, wrong type
            {"id": "A1", "type": "action", "start": 42, "end": 45},     # optional: not counted
            {"id": "A2", "type": "action", "start": 70, "end": 75}]     # wrong
    m = match(pred, gold)
    assert (m["expected"], m["found"], m["wrong"], m["optional_matched"], m["type_ok"]) == (2, 1, 1, 1, 0)
    assert m["missed"] == ["A2"]


def test_open_question_needs_a_question_said():
    s = _state_with_one_chunk()
    no, reason = check_item({"type": "open_question", "what": "x", "quote": "on parle du KYC aujourd'hui",
                             "segments": ["S001"]}, s, 0)
    yes, _ = check_item({"type": "open_question", "what": "x", "quote": "qui s'en charge", "segments": ["S004"]}, s, 0)
    assert no is None and reason.startswith("question ouverte sans") and yes is not None


def test_answer_copying_the_passage_is_retried_then_dropped(tmp_path):
    copy_all = [{"type": "action", "what": s["text"], "who": None, "when": None, "quote": s["text"],
                 "segments": [f"S00{i}"]} for i, s in enumerate(SEGMENTS * 3, 1)][:5]
    state = make_state(tmp_path)
    state.chunk_seconds = 1000  # one passage of 4 segments
    llm = FakeLLM([copy_all, copy_all])
    state = run_meeting(state, None, llm=llm, log=lambda *_: None)
    assert state.items == [] and state.rejected[-1]["reason"] == "recopie du passage"
    assert "ATTENTION" in llm.prompts[-1]
