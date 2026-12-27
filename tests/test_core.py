"""Unit tests for the dataset preparation logic (no GPU, no audio needed)."""
import pytest

from meeting_assistant.align import align, normalize, wer_report
from meeting_assistant.glossary import find_terms, surface_forms
from meeting_assistant.sources import CLIP, HOST, TITLE, _is_caps_title
from meeting_assistant.data_prep.auto_resolve import contains, sound_key
from meeting_assistant.data_prep.build import join_whisper_words, marked_paragraphs
from meeting_assistant.data_prep.finalize import parse


# --- text normalisation and error rate ------------------------------------------------------------
def test_normalize_splits_apostrophes_hyphens_and_drops_punctuation():
    assert normalize("L’intégrité, c'est-à-dire : OK !") == ["l", "intégrité", "c", "est", "à", "dire", "ok"]


def test_wer_counts_one_substitution():
    r = wer_report(["le", "champ", "obligatoire"], ["le", "chant", "obligatoire"])
    assert r["substitutions"] == 1 and r["wer"] == pytest.approx(1 / 3, abs=1e-3)


# --- alignment: PDF paragraphs get the times of the matching Whisper words ------------------------
def _segments(words):
    return [{"words": [{"w": w, "start": float(i), "end": i + 0.5} for i, w in enumerate(words)]}]


def test_align_gives_each_paragraph_its_time_span():
    turns = [{"text": "Bonjour à tous."}, {"text": "Parlons de BCBS 239."}]
    res = align(turns, _segments(["bonjour", "à", "tous", "parlons", "de", "bcbs", "239"]))
    assert [(t["start"], t["end"]) for t in res["turns"]] == [(0.0, 2.5), (3.0, 6.5)]
    assert res["wer"]["wer"] == 0


def test_align_reports_long_speech_missing_from_the_pdf():
    turns = [{"text": "Début."}, {"text": "Fin."}]
    extra = "un jingle publicitaire qui ne figure pas dans le pdf".split()
    res = align(turns, _segments(["début", *extra, "fin"]), min_gap_words=8)
    assert [g["kind"] for g in res["mismatches"]] == ["dans_audio_pas_dans_pdf"]


# --- glossary matching -------------------------------------------------------------------------------
def test_surface_forms_split_acronym_in_parentheses():
    assert set(surface_forms("Cour de justice de l’Union européenne (CJUE)")) >= {"CJUE", "Cour de justice de l’Union européenne"}


def test_longest_term_wins_and_case_variants_merge():
    gloss = [{"term": "LCB-FT"}, {"term": "LCB"}, {"term": "FT"}, {"term": "Data Lineage"}, {"term": "Data lineage"}]
    found = find_terms(normalize("La LCB-FT repose sur le data lineage."), gloss)
    assert found == {"LCB-FT": 1, "Data Lineage": 1}


def test_plural_and_feminine_forms_count_as_the_term():
    gloss = [{"term": "Vigilance renforcée"}, {"term": "Carte bancaire"}, {"term": "KYC"}]
    found = find_terms(normalize("Des mesures de vigilance renforcées sur les cartes bancaires et le KYC."), gloss)
    assert found == {"Vigilance renforcée": 1, "Carte bancaire": 1, "KYC": 1}


# --- PDF transcript parsing ---------------------------------------------------------------------------
@pytest.mark.parametrize("line,speaker", [("LUCILE : Bienvenue", "LUCILE"), ("INVITÉE 2 : Oui", "INVITÉE 2")])
def test_host_speaker_labels(line, speaker):
    assert HOST.match(line).group(1) == speaker


def test_radio_clip_label_gives_station_and_name():
    m = CLIP.match("Extrait radio RTL : Yves Calvi")
    assert (m.group(1), m.group(2)) == ("RTL", "Yves Calvi")


@pytest.mark.parametrize("line", ["Introduction", "Partie 2 — Qualité", "Troisième partie — Le monitoring",
                                  "Conclusion — Les points essentiels"])
def test_section_titles_are_dropped(line):
    assert TITLE.match(line)


def test_caps_title_but_not_normal_sentence():
    assert _is_caps_title("LES DESSOUS DES CARTES BANCAIRES")
    assert not _is_caps_title("La carte bancaire est utilisée.")


# --- review file generation and pre-sorting ----------------------------------------------------------
def test_whisper_pieces_are_glued_back():
    words = [{"w": "l", "start": 0.0}, {"w": "'intégrité", "start": 0.2}, {"w": "des", "start": 0.6}]
    assert [w for w, _ in join_whisper_words(words)] == ["l'intégrité", "des"]


def test_review_marks_only_real_disagreements():
    turns = [{"text": "Le taux des champs obligatoires."}]
    words = [{"w": w, "start": float(i)} for i, w in enumerate(["Le", "taux", "des", "chances", "obligatoires."])]
    paras, n = marked_paragraphs(turns, words, clip_start=0.0)
    assert n == 1 and "[[@00:03 PDF: champs | WHISPER: chances]]" in paras[0]


def test_homophones_share_a_sound_key():
    assert sound_key(["renforcée"]) == sound_key(["renforcées"])
    assert sound_key(["au", "responsable"]) == sound_key(["aux", "responsables"])
    assert sound_key(["champs"]) != sound_key(["chances"])


def test_contains_needs_the_whole_sequence():
    assert contains(["a", "b", "c"], ["b", "c"]) and not contains(["a", "b", "c"], ["c", "b"])


def test_priority_order_puts_known_confusions_and_acronyms_first():
    from meeting_assistant.vocabulary import ordered_terms
    gloss = [{"term": "Vigilance renforcée", "definition": "d", "variants": []},
             {"term": "KYC", "definition": "d", "variants": []},
             {"term": "TRACFIN", "definition": "d", "variants": ["Trac fin"]}]
    assert ordered_terms(gloss, "priority") == ["TRACFIN", "KYC", "Vigilance renforcée"]
    assert ordered_terms(gloss, "glossary") == ["Vigilance renforcée", "KYC", "TRACFIN"]


def test_prompt_stops_at_the_token_budget():
    from meeting_assistant.vocabulary import PROMPT_HEAD, build_prompt
    count_words = lambda s: len(s.split())  # noqa: E731
    budget = count_words(PROMPT_HEAD) + 2
    prompt, kept = build_prompt(["KYC", "PPE", "TRACFIN"], count_words, budget)
    assert kept == ["KYC", "PPE"] and prompt.endswith("KYC, PPE.")


def test_term_scores_count_found_missed_and_invented():
    from meeting_assistant.evaluation.transcription import term_scores
    s = term_scores({"KYC": 2, "TRACFIN": 1}, {"KYC": 1, "PPE": 1})
    assert (s["terms_found"], s["terms_expected"], s["terms_invented"]) == (1, 3, 1)
    assert s["missed_terms"] == ["KYC", "TRACFIN"]


def test_speech_regions_are_grouped_into_bounded_chunks():
    from meeting_assistant.asr import group_regions
    regions = [{"start": 0, "end": 8}, {"start": 10, "end": 18}, {"start": 20, "end": 28}, {"start": 30, "end": 75}]
    assert group_regions(regions, max_n=20) == [(0, 18), (20, 28), (30, 50), (50, 70), (70, 75)]


@pytest.mark.parametrize("seg,expected", [
    ({"text": "Sous-titrage ST' 501", "no_speech_prob": 0.2, "start": 0, "end": 3}, True),
    ({"text": "Euh", "no_speech_prob": 0.9, "start": 0, "end": 0.4}, True),
    ({"text": "Le KYC est essentiel.", "no_speech_prob": 0.9, "start": 0, "end": 3}, False),
    ({"text": "Oui.", "no_speech_prob": 0.1, "start": 0, "end": 0.4}, False),
])
def test_hallucination_filter(seg, expected):
    from meeting_assistant.asr import is_hallucination
    assert is_hallucination(seg) is expected


def test_finalize_parse_strips_sentence_timestamps(tmp_path):
    f = tmp_path / "x.review.md"
    f.write_text("<!-- notes -->\n# x\n\nstatut: relu\n\n**LUCILE** `@00:00` Bonjour.\n`@00:04` Merci.\n", encoding="utf-8")
    status, paras = parse(f)
    assert status == "relu" and paras == [{"speaker": "LUCILE", "start_in_clip": 0, "text": "Bonjour. Merci."}]


# --- LLM term correction (no LLM needed: the checks and the application are plain code) ------------------
GLOSS = [{"term": "LCB-FT", "variants": ["LCB FT"]}, {"term": "KYC (Know Your Customer)", "variants": []},
         {"term": "Déduplication", "variants": []}, {"term": "Doublon", "variants": []},
         {"term": "Entrepôt de données", "variants": []}, {"term": "Cartographie des flux", "variants": []},
         {"term": "Google Pay", "variants": []}]


@pytest.mark.parametrize("wrong,term,ok", [
    ("scbft", "LCB-FT", True),                 # looks like the term
    ("détuplication", "Déduplication", True),
    ("qic", "KYC", True),                      # short spoken acronym
    ("chat", "Licorne", False),                # not in the glossary
    ("absent", "Doublon", False),              # not in the text
    ("le doublon", "Déduplication", False),    # would replace another glossary term
    ("une longue phrase entière sans aucun rapport", "LCB-FT", False),
    ("profitable", "KYC", False),              # too different
    ("entrepôts", "Entrepôt de données", False),   # adds words never said
    ("cartographier", "Cartographie des flux", False),
    ("google", "Google Pay", False),
])
def test_correction_checks(wrong, term, ok):
    from meeting_assistant.correction import allowed_forms, check
    text = ("La scbft et la détuplication du qic chat le doublon une longue phrase entière sans aucun rapport "
            "profitable entrepôts cartographier google")
    form, _ = check({"wrong": wrong, "term": term}, text, allowed_forms(GLOSS), GLOSS)
    assert (form is not None) is ok


def test_correction_keeps_timestamps_and_whisper_text(monkeypatch):
    from meeting_assistant import correction
    answer = {"corrections": [{"wrong": "scbft", "term": "LCB-FT"}, {"wrong": "chat", "term": "Licorne"}]}
    monkeypatch.setattr(correction, "chat_json", lambda *a, **k: (answer, {"seconds": 1.0}))
    segs = [{"start": 0.0, "end": 2.0, "text": "La scbft est claire."}, {"start": 2.0, "end": 3.0, "text": "Oui."}]
    out = correction.correct_segments(segs, GLOSS, log=lambda *_: None)
    assert out["segments"][0] == {"start": 0.0, "end": 2.0, "text": "La LCB-FT est claire.",
                                  "whisper_text": "La scbft est claire."}
    assert segs[0]["text"] == "La scbft est claire."  # input untouched
    assert [t["accepted"] for t in out["trace"]] == [True, False]
