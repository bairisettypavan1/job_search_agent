"""Remembers jobs already sent/assessed so each morning's email only contains NEW postings."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path


class SeenStore:
    def __init__(self, path: Path, forget_after_days: int = 60):
        self.path = path
        self.forget_after_days = forget_after_days
        self.seen: dict[str, str] = {}
        if path.exists():
            try:
                self.seen = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                self.seen = {}

    def __contains__(self, key: str) -> bool:
        return key in self.seen

    def add(self, keys: list[str]) -> None:
        today = date.today().isoformat()
        for k in keys:
            self.seen.setdefault(k, today)

    def save(self) -> None:
        cutoff = (date.today() - timedelta(days=self.forget_after_days)).isoformat()
        self.seen = {k: d for k, d in self.seen.items() if d >= cutoff}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.seen, indent=0, sort_keys=True), encoding="utf-8")
