"""Extract the PDF transcripts (-> data/work/pdf_references) and the Word glossaries
(-> data/dataset/glossaries) from data/original, and write data/work/manifest.json.

Usage: meeting data extract
"""
from __future__ import annotations

from pathlib import Path

from meeting_assistant.paths import GLOSSARIES, MANIFEST, ORIGINAL, PDF_REFS, write_json
from meeting_assistant.sources import extract_glossary, extract_reference

# recording_id -> (audio, reference pdf, glossary docx)
RECORDINGS = {
    "ep1_cartes": ("Audio 1_Carte bancaire & Economie/Episode 1.mp3",
                   "Audio 1_Carte bancaire & Economie/Transcript EP 1.pdf",
                   "Audio 1_Carte bancaire & Economie/Dictionnaire_metier_Podcasts.docx"),
    "ep2_productivite": ("Audio 1_Carte bancaire & Economie/Episode 2.mp3",
                         "Audio 1_Carte bancaire & Economie/Transcript EP 2.pdf",
                         "Audio 1_Carte bancaire & Economie/Dictionnaire_metier_Podcasts.docx"),
    "bcbs239": ("Audio 2_BCBS239/BCBS239_DataGov.mp3",
                "Audio 2_BCBS239/Transcript.pdf",
                "Audio 2_BCBS239/Dictionnaire_metier_BCBS_239.docx"),
    "blanchiment": ("Audio 3_LCB_FT_Droit/Blanchiment.mp3",
                    "Audio 3_LCB_FT_Droit/Transcript Audio 3.pdf",
                    "Audio 3_LCB_FT_Droit/Dictionnaire_metier_Criminalite_financiere_LCB-FT.docx"),
    "lcbft": ("Audio 4_LCB_FT/LCB-FT.mp3",
              "Audio 4_LCB_FT/Transcript Audio 4.pdf",
              "Audio 4_LCB_FT/Dictionnaire_metier_LCB-FT.docx"),
}
# Our glossary files (data/dataset/glossaries) get English names.
GLOSSARY_NAME = {
    "Dictionnaire_metier_Podcasts.docx": "glossary_podcasts.json",
    "Dictionnaire_metier_BCBS_239.docx": "glossary_bcbs239.json",
    "Dictionnaire_metier_Criminalite_financiere_LCB-FT.docx": "glossary_financial_crime.json",
    "Dictionnaire_metier_LCB-FT.docx": "glossary_aml_cft.json",
}


def run() -> None:
    manifest = {}
    done_glossaries = {}
    for rid, (audio, pdf, gloss) in RECORDINGS.items():
        ref = extract_reference(ORIGINAL / pdf, rid)
        d = ref.to_dict()
        d["source_pdf"] = pdf
        write_json(PDF_REFS / f"{rid}.json", d)

        gname = GLOSSARY_NAME[Path(gloss).name]
        if gname not in done_glossaries:
            entries = extract_glossary(ORIGINAL / gloss)
            write_json(GLOSSARIES / gname, entries)
            done_glossaries[gname] = len(entries)

        # audio / reference_pdf: relative to data/original ; glossary: file in data/dataset/glossaries
        manifest[rid] = {"audio": audio, "reference_pdf": pdf, "glossary": gname}
        speakers = sorted({t.speaker for t in ref.turns if t.speaker})
        print(f"{rid:18s} {len(ref.text.split()):5d} mots  {len(ref.turns):3d} paragraphes  "
              f"{len(ref.dropped):2d} lignes retirées  locuteurs={speakers}")

    write_json(MANIFEST, manifest)
    for g, n in done_glossaries.items():
        print(f"glossaire {g}: {n} termes")
