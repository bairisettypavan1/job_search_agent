"""Gemini assessment: structured fit score, reasons, skill gaps and a tailored application pitch."""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Literal

from pydantic import BaseModel

from .models import Job

log = logging.getLogger(__name__)


class FatalAIError(RuntimeError):
    """Key/billing/permission problems: retrying can't help, so stop calling the API for this run."""


class JobAssessment(BaseModel):
    job_id: str
    fit_score: int
    verdict: Literal["apply", "maybe", "skip"]
    reason: str
    missing_skills: list[str]
    years_required: int | None
    pitch: str


PROMPT = """You are a strict, realistic tech recruiter screening jobs for ONE candidate.

CANDIDATE
{resume}
Total professional experience: about {years} years. Target: roles needing 0-2 years.

TASK
For each job below, return one assessment object:
- job_id: copy exactly.
- fit_score (0-100): how likely this candidate gets shortlisted. Weigh: stack overlap (GenAI/LLM/RAG/
  Python/FastAPI or C#/.NET/Angular), seniority fit, and whether must-have requirements are met.
  90+ = near-perfect, 70-89 = strong, 50-69 = worth a try, <50 = poor.
- verdict: "apply" (strong), "maybe", or "skip" (wrong stack, too senior, not a software role, or a
  scam/training-fee/"pay to join" listing).
- reason: ONE sentence, specific (name the overlapping skills or the blocker).
- missing_skills: up to 4 must-have skills the job asks for that the candidate lacks.
- years_required: minimum years of experience required, or null if not stated.
- pitch: 3-4 sentence first-person note the candidate can paste into the application / recruiter message.
  Tie the candidate's REAL projects to this job's needs. Never invent skills, employers or numbers.
  No greeting, no sign-off, no buzzword filler.

JOBS
{jobs_json}
"""


def _job_payload(job: Job, idx: int) -> dict[str, Any]:
    return {
        "job_id": str(idx),
        "title": job.title,
        "company": job.company,
        "location": job.location or job.location_tag,
        "description": job.description[:3500],
    }


class GeminiAssessor:
    def __init__(self, api_key: str, models: list[str], profile: dict[str, Any], batch_size: int = 5, pause: float = 7):
        from google import genai  # imported lazily so --no-llm runs don't need it

        self.client = genai.Client(api_key=api_key)
        self.models = models
        self.profile = profile
        self.batch_size = batch_size
        self.pause = pause
        self.errors = 0
        self.model_used: str | None = None
        self.fatal: str | None = None

    def _call(self, prompt: str) -> list[JobAssessment]:
        from google.genai import types

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=list[JobAssessment],
            temperature=0.2,
        )
        candidates = [self.model_used] if self.model_used else self.models
        last_err: Exception | None = None
        for model in candidates:
            for attempt in range(3):
                try:
                    resp = self.client.models.generate_content(model=model, contents=prompt, config=config)
                    parsed = resp.parsed
                    if parsed is None:  # fall back to manual parsing
                        parsed = [JobAssessment.model_validate(x) for x in json.loads(resp.text)]
                    self.model_used = model
                    return list(parsed)
                except Exception as e:
                    last_err = e
                    msg = str(e)
                    if any(s in msg for s in ("401", "403", "PERMISSION_DENIED", "API_KEY_INVALID", "UNAUTHENTICATED")):
                        raise FatalAIError(msg[:300]) from e
                    if "404" in msg or "NOT_FOUND" in msg or "not found" in msg.lower():
                        log.warning("Model %s unavailable, trying next", model)
                        break  # next model
                    wait = 30 * (attempt + 1) if ("429" in msg or "RESOURCE_EXHAUSTED" in msg) else 5
                    log.warning("Gemini error (%s, attempt %d): %s", model, attempt + 1, msg[:200])
                    time.sleep(wait)
        raise RuntimeError(f"All Gemini attempts failed: {last_err}")

    def assess(self, jobs: list[Job]) -> int:
        """Annotate jobs in place. Returns how many were assessed successfully."""
        ok = 0
        for start in range(0, len(jobs), self.batch_size):
            batch = jobs[start:start + self.batch_size]
            payload = [_job_payload(j, start + i) for i, j in enumerate(batch)]
            prompt = PROMPT.format(
                resume=self.profile.get("resume", ""),
                years=self.profile.get("experience_years", 0),
                jobs_json=json.dumps(payload, ensure_ascii=False, indent=1),
            )
            try:
                results = {r.job_id: r for r in self._call(prompt)}
            except FatalAIError as e:
                self.fatal = str(e)
                self.errors += len(jobs) - start
                log.error("AI disabled for this run (key/billing/permission problem): %s", self.fatal)
                break
            except Exception as e:
                self.errors += 1
                log.error("AI batch %d failed: %s", start // self.batch_size, str(e)[:300])
                continue
            for i, job in enumerate(batch):
                r = results.get(str(start + i))
                if r is None:
                    self.errors += 1
                    continue
                job.ai_score = max(0, min(100, r.fit_score))
                job.ai_verdict = r.verdict
                job.ai_reason = r.reason.strip()
                job.missing_skills = [s.strip() for s in r.missing_skills if s.strip()][:4]
                job.pitch = r.pitch.strip()
                if r.years_required is not None and job.min_years is None:
                    job.min_years = r.years_required
                ok += 1
            log.info("AI assessed %d/%d jobs", ok, len(jobs))
            if start + self.batch_size < len(jobs):
                time.sleep(self.pause)
        return ok
