"""List the glossary terms actually spoken in each excerpt (from the validated text).

Writes `terms` ({term: count}) into data/dataset/annotations.json and prints a summary.
"""
from __future__ import annotations


from meeting_assistant.align import normalize
from meeting_assistant.glossary import find_terms, load_glossary
from meeting_assistant.paths import ANNOTATIONS, DATASET, read_json, write_json

# The podcast glossary covers two episodes: keep each episode's own section.
PART = {"ep1_cartes": "EPISODE I", "ep2_productivite": "PARTIE II"}


def run() -> None:
    ann = read_json(ANNOTATIONS)
    for ex in ann["excerpts"]:
        if not ex.get("text"):
            print(f"{ex['excerpt_id']}: pas encore relu, ignoré")
            continue
        text = (DATASET / ex["text"]).read_text(encoding="utf-8")
        gloss = load_glossary(DATASET / ex["glossary"], PART.get(ex["recording_id"]))
        terms = find_terms(normalize(text), gloss)
        ex["terms"] = dict(sorted(terms.items(), key=lambda kv: (-kv[1], kv[0])))
        print(f"\n{ex['excerpt_id']} ({len(terms)} termes, {sum(terms.values())} occurrences)")
        print("  " + ", ".join(f"{t} ×{n}" if n > 1 else t for t, n in ex["terms"].items()))
    write_json(ANNOTATIONS, ann)
