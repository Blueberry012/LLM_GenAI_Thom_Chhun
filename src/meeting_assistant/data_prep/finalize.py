"""Turn reviewed files (statut: relu) into verbatim reference texts.

Checks that no [[...]] marker is left, writes data/dataset/texts/<id>.txt and fills `text` and
`paragraphs` in data/dataset/annotations.json. Files still "à relire" are listed and skipped.
"""
from __future__ import annotations

import re
from pathlib import Path

from meeting_assistant.paths import ANNOTATIONS, REVIEWS, TEXTS, read_json, write_json

COMMENT = re.compile(r"<!--.*?-->", re.S)
MARK = re.compile(r"\[\[.*?\]\]", re.S)


def parse(review: Path) -> tuple[str, list[dict]]:
    text = COMMENT.sub("", review.read_text(encoding="utf-8"))
    status = re.search(r"^statut:\s*(.+)$", text, re.M)
    paras = []
    for block in re.split(r"\n\s*\n", text):
        m = re.match(r"^\s*(?:\*\*(.+?)\*\*\s*)?`@(\d\d):(\d\d)`\s*(.*)$", block.strip(), re.S)
        if m:
            body = re.sub(r"`@\d\d:\d\d`", " ", m.group(4))  # per-sentence timestamps
            paras.append({"speaker": m.group(1), "start_in_clip": int(m.group(2)) * 60 + int(m.group(3)),
                          "text": " ".join(body.split())})
    return (status.group(1).strip().lower() if status else "?"), paras


def run() -> int:
    ann = read_json(ANNOTATIONS)
    ok, todo, errors = 0, [], []
    for ex in ann["excerpts"]:
        status, paras = parse(REVIEWS / f"{ex['excerpt_id']}.review.md")
        if status != "relu":
            todo.append(ex["excerpt_id"])
            continue
        left = [m for p in paras for m in MARK.findall(p["text"])]
        if left:
            errors.append(f"{ex['excerpt_id']}: {len(left)} désaccord(s) non tranché(s), ex. {left[0][:80]}")
            continue
        TEXTS.mkdir(parents=True, exist_ok=True)
        (TEXTS / f"{ex['excerpt_id']}.txt").write_text(" ".join(p["text"] for p in paras), encoding="utf-8")
        ex["text"] = f"texts/{ex['excerpt_id']}.txt"
        ex["paragraphs"] = paras
        ok += 1
    write_json(ANNOTATIONS, ann)
    print(f"{ok} extrait(s) finalisé(s).")
    if todo:
        print("Encore à relire :", ", ".join(todo))
    for e in errors:
        print("ERREUR", e)
    return 1 if errors else 0
