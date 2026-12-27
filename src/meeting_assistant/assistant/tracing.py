"""One JSON line per event in runs/<run>/trace.jsonl: nodes, transitions, tool and model calls, checks."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class Tracer:
    def __init__(self, path: Path | None):
        self.path = path
        self.events: list[dict] = []
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, event: str, **details: Any) -> None:
        row = {"time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "event": event, **details}
        self.events.append(row)
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
