"""Keyword pre-score (free, instant) used to decide which jobs are worth an AI call."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import Job


@dataclass(frozen=True)
class Skill:
    name: str
    weight: int
    pattern: re.Pattern[str]


def _alias_pattern(aliases: list[str]) -> re.Pattern[str]:
    # custom boundaries so "C#", ".NET" and "ASP.NET" match but "Java" does not match "JavaScript"
    alts = "|".join(re.escape(a.lower()) for a in sorted(aliases, key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alts})(?![a-z0-9#+])")


def build_skills(profile: dict[str, Any]) -> list[Skill]:
    weights = profile.get("skill_weights", {})
    skills = []
    for tier, entries in profile.get("skills", {}).items():
        for entry in entries:
            aliases = [a.strip() for a in entry.split("|") if a.strip()]
            skills.append(Skill(aliases[0], int(weights.get(tier, 1)), _alias_pattern(aliases)))
    return skills


class RuleScorer:
    FULL_MARKS_POINTS = 20   # roughly 6-7 core skills mentioned = full skill credit
    SKILL_PART = 80
    TITLE_BONUS = 20

    def __init__(self, profile: dict[str, Any]):
        self.skills = build_skills(profile)
        self.title_pattern = _alias_pattern(profile.get("target_title_keywords", []))

    def score(self, job: Job) -> int:
        text = f"{job.title}\n{job.description}".lower()
        matched = [s for s in self.skills if s.pattern.search(text)]
        job.matched_skills = [s.name for s in matched]
        points = sum(s.weight for s in matched)
        skill_part = min(1.0, points / self.FULL_MARKS_POINTS) * self.SKILL_PART
        title_part = self.TITLE_BONUS if self.title_pattern.search(job.title.lower()) else 0
        job.rule_score = round(skill_part + title_part)
        return job.rule_score


def final_score(job: Job, location_boost: int) -> int:
    """Blend AI judgement (if available) with the keyword score, then add location priority."""
    base = job.rule_score if job.ai_score is None else round(0.7 * job.ai_score + 0.3 * job.rule_score)
    job.final_score = max(0, min(100, base + location_boost))
    return job.final_score
