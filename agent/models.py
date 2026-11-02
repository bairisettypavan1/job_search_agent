from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import Any


def clean(value: Any) -> str:
    """Convert scraped values to str, treating None/NaN/NaT as empty (the old crash.log bug)."""
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    text = str(value).strip()
    return "" if text.lower() in {"nan", "nat", "none"} else text


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9#+.]+", " ", text.lower()).strip()


@dataclass
class Job:
    title: str
    company: str
    location: str
    site: str
    url: str
    direct_url: str = ""
    description: str = ""
    is_remote: bool = False
    date_posted: str = ""
    experience_text: str = ""     # e.g. Naukri's "3-6 Yrs"
    search_location: str = ""     # which configured location produced this row

    # filled in by the pipeline
    location_tag: str = ""        # "Hyderabad" | "Remote (India)"
    min_years: int | None = None
    matched_skills: list[str] = field(default_factory=list)
    rule_score: int = 0
    ai_score: int | None = None
    ai_verdict: str = ""
    ai_reason: str = ""
    missing_skills: list[str] = field(default_factory=list)
    pitch: str = ""
    final_score: int = 0

    @property
    def key(self) -> str:
        """Stable identity across sites/days: same title at the same company = same job."""
        raw = f"{_norm(self.title)}|{_norm(self.company)}"
        return hashlib.sha1(raw.encode()).hexdigest()[:16]

    @property
    def apply_url(self) -> str:
        return self.direct_url or self.url
