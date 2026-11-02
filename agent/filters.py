"""Cheap, deterministic hard filters. These run before any AI call, so they work even if the AI is down."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from .models import Job

_YEARS = re.compile(
    r"(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)",
    re.IGNORECASE,
)
_EXP_CONTEXT = re.compile(r"exp", re.IGNORECASE)


def min_years_required(job: Job) -> int | None:
    """Lowest experience requirement mentioned (lenient: '0-2 yrs ... 5+ yrs preferred' -> 0)."""
    if job.experience_text:  # Naukri gives a structured "3-6 Yrs"
        m = re.search(r"(\d{1,2})", job.experience_text)
        if m:
            return int(m.group(1))

    text = f"{job.title}\n{job.description}"
    found: list[int] = []
    for m in _YEARS.finditer(text):
        years = int(m.group(1))
        if years > 25:  # "company with 30 years of history"
            continue
        window = text[max(0, m.start() - 60): m.end() + 60]
        if _EXP_CONTEXT.search(window):
            found.append(years)
    return min(found) if found else None


def _word_regex(words: list[str]) -> re.Pattern[str]:
    alts = "|".join(re.escape(w.lower()) for w in words)
    return re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9])")


def classify_location(job: Job, f: dict[str, Any]) -> str | None:
    """Return 'Hyderabad', 'Remote (India)' or None (outside the allowed locations)."""
    loc = job.location.lower()
    if any(k in loc for k in f["hyderabad_keywords"]):
        return "Hyderabad"
    # Indeed abbreviates Telangana as "TS, IN"; LinkedIn sometimes just says "India"
    tokens = {t for t in re.split(r"[^a-z]+", loc) if t}
    if job.search_location == "Hyderabad" and tokens <= {"ts", "in", "india"}:
        return "Hyderabad"

    remote_words = f["remote_keywords"]
    remote = job.is_remote or any(k in loc for k in remote_words) or any(k in job.title.lower() for k in remote_words)
    if not remote:
        return None

    leftover = loc
    for k in remote_words:
        leftover = leftover.replace(k, "")
    leftover = re.sub(r"[^a-z]+", "", leftover)
    if not leftover or any(k in loc for k in f["india_keywords"]) or "in" in tokens:
        return "Remote (India)"
    return None  # remote but tied to another country


def dedupe(jobs: list[Job]) -> list[Job]:
    """Same job often appears on several sites/searches; keep the richest copy."""
    best: dict[str, Job] = {}
    for job in jobs:
        cur = best.get(job.key)
        if cur is None or (len(job.description), bool(job.direct_url)) > (len(cur.description), bool(cur.direct_url)):
            best[job.key] = job
    return list(best.values())


def apply_filters(jobs: list[Job], f: dict[str, Any]) -> tuple[list[Job], Counter[str]]:
    title_block = _word_regex(f["exclude_title_keywords"])
    max_years = f["max_years_experience"]
    kept: list[Job] = []
    dropped: Counter[str] = Counter()

    for job in jobs:
        if title_block.search(job.title.lower()):
            dropped["seniority/excluded title"] += 1
            continue
        tag = classify_location(job, f)
        if tag is None:
            dropped["location"] += 1
            continue
        job.location_tag = tag
        job.min_years = min_years_required(job)
        if job.min_years is not None and job.min_years > max_years:
            dropped["experience"] += 1
            continue
        kept.append(job)
    return kept, dropped
