"""Extract reference transcripts (PDF) and business glossaries (DOCX) into plain data.

The reference transcripts are kept as close to the source as possible: we only drop page
furniture (headers, section titles) and split off speaker labels. Nothing is rewritten.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

import docx
import pymupdf

# Lines that are document furniture, never spoken.
FURNITURE = [
    re.compile(r"^BDF-PUBLIC$"),
    re.compile(r"^L[’']Éco en court\s*[–-]\s*Saison", re.I),
    re.compile(r"^Voir moins$"),
    re.compile(r"^À propos de "),
    re.compile(r"^Hébergé par Ausha"),
    re.compile(r"^Visitez ausha", re.I),
    re.compile(r"^pour plus d'informations\.?$"),
]
# Section titles: "Introduction", "Partie 2 — ...", "Troisième partie — ...", "Conclusion — ..."
TITLE = re.compile(
    r"^(Introduction|Conclusion|Partie \d+|(Première|Deuxième|Troisième|Quatrième|Cinquième|Sixième) partie)"
    r"(\s*[—–-].*)?$")
# "LUCILE : text", "INVITÉE 2 : text"
HOST = re.compile(r"^([A-ZÀ-Ý]{3,}(?: \d+)?)\s*:\s*(.*)$")
# A lone bullet line: the next line is a speaker name (blanchiment PDF: "•" then "Romain Laventure").
BULLET = re.compile(r"^[•\-–]$")
# "Extrait radio RTL : Yves Calvi" (whole line is a label)
CLIP = re.compile(r"^Extrait radio (.+?)\s*:\s*(.+)$")
END_PUNCT = re.compile(r"[.!?…:;»\"”)]$")


def _is_caps_title(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters)


@dataclass
class Turn:
    text: str
    speaker: str | None = None


@dataclass
class Reference:
    recording_id: str
    source_pdf: str
    turns: list[Turn] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)  # removed lines, kept for human review

    @property
    def text(self) -> str:
        return " ".join(t.text for t in self.turns)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["text"] = self.text
        d["n_words"] = len(self.text.split())
        return d


def extract_reference(pdf: Path, recording_id: str) -> Reference:
    """Line-based: drop furniture and titles, detect speaker labels, rebuild paragraphs from PDF blocks."""
    ref = Reference(recording_id=recording_id, source_pdf=str(pdf))
    speaker: str | None = None
    new_para = True
    with pymupdf.open(pdf) as doc:
        blocks = [b[4] for page in doc for b in page.get_text("blocks") if b[6] == 0]

    def add(text: str) -> None:
        nonlocal new_para
        text = text.lstrip("• ").strip()
        if not text:
            return
        last = ref.turns[-1] if ref.turns else None
        # Continue the previous paragraph when it was cut mid-sentence (page or block break).
        if last and last.speaker == speaker and (not new_para or not END_PUNCT.search(last.text)):
            last.text += " " + text
        else:
            ref.turns.append(Turn(text=text, speaker=speaker))
        new_para = False

    after_bullet = False
    for block in blocks:
        new_para = True
        for line in (" ".join(l.split()) for l in block.splitlines()):
            if not line:
                continue
            if BULLET.match(line):
                after_bullet = True
                continue
            if after_bullet:
                after_bullet = False
                if len(line) < 40 and not END_PUNCT.search(line):
                    speaker, new_para = line, True
                    continue
            if m := CLIP.match(line):
                speaker = f"{m.group(2)} ({m.group(1)})"
                new_para = True
                continue
            if m := HOST.match(line):
                speaker = m.group(1)
                new_para = True
                add(m.group(2))
                continue
            if any(p.search(line) for p in FURNITURE) or TITLE.match(line) or _is_caps_title(line):
                ref.dropped.append(line)
                continue
            add(line)
    return ref


def extract_glossary(path: Path) -> list[dict]:
    """Return [{term, definition, category}] from the DOCX tables; category = the heading above each table."""
    d = docx.Document(path)
    entries: list[dict] = []
    category = None
    part = None  # "Episode I — ..." / "PARTIE II — ..." when one glossary covers several recordings
    for el in d.element.body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            txt = "".join(t.text or "" for t in el.iter() if t.tag.endswith("}t")).strip()
            if re.match(r"^(Episode|Épisode|PARTIE)\s+[IVX]+\b", txt, re.I):
                part = txt
            elif txt:
                category = txt
        elif tag == "tbl":
            table = docx.table.Table(el, d)
            is_variant_table = "variante" in (category or "").lower()
            for i, row in enumerate(table.rows):
                cells = [c.text.strip() for c in row.cells]
                if i == 0 and cells[0].lower().startswith(("terme", "forme")):
                    continue  # header row
                if len(cells) < 2 or not cells[0]:
                    continue
                entry = {"term": cells[0], "category": category, "part": part}
                if is_variant_table:
                    # Second column lists ASR confusions / alternative spoken forms, not a definition.
                    entry["kind"] = "variants"
                    entry["variants"] = [v.strip(" .") for v in cells[1].split(";") if v.strip(" .")]
                else:
                    entry["kind"] = "definition"
                    entry["definition"] = cells[1]
                entries.append(entry)
    return entries
