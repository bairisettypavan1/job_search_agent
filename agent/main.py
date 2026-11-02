"""Daily pipeline: scrape -> dedupe -> filter -> drop already-seen -> keyword score -> AI assess -> email.

Usage:
    python -m agent.main                  # full run, sends the email
    python -m agent.main --dry-run        # no email; writes output/digest_<date>.html instead
    python -m agent.main --no-llm         # skip Gemini (keyword ranking only)
    python -m agent.main --max-searches 2 # quick smoke test
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import date

from .config import ROOT, load_secrets, load_yaml
from .filters import apply_filters, dedupe
from .models import Job
from .notify import build_html, send_email, subject_line, to_csv
from .scoring import RuleScorer, final_score
from .scrape import scrape_all
from .storage import SeenStore

log = logging.getLogger("agent")


def run(dry_run: bool = False, no_llm: bool = False, max_searches: int | None = None, ignore_seen: bool = False) -> int:
    cfg = load_yaml("config.yaml")
    profile = load_yaml("profile.yaml")
    secrets = load_secrets()
    today = date.today()
    sc = cfg["scoring"]
    boosts = {loc["name"]: int(loc.get("priority_boost", 0)) for loc in cfg["search"]["locations"]}

    # 1. Scrape
    raw, scrape_stats = scrape_all(cfg["search"], max_searches=max_searches)
    stats: dict[str, object] = {"scraped": len(raw), **scrape_stats}
    log.info("Scraped %d rows (%d/%d searches failed)", len(raw), scrape_stats["failed_searches"], scrape_stats["searches"])
    if not raw:
        log.error("Every search returned nothing - sites are probably blocking this machine/IP.")
        return 2

    # 2. Dedupe + hard filters
    jobs = dedupe(raw)
    stats["unique"] = len(jobs)
    jobs, dropped = apply_filters(jobs, cfg["filters"])
    stats["filtered"] = len(jobs)

    # 3. Only jobs not already sent/assessed on an earlier day
    seen = SeenStore(ROOT / cfg["storage"]["seen_file"], cfg["storage"].get("forget_after_days", 60))
    if not ignore_seen:
        jobs = [j for j in jobs if j.key not in seen]
    stats["new"] = len(jobs)

    # 4. Keyword pre-score
    scorer = RuleScorer(profile)
    for j in jobs:
        scorer.score(j)
    low = sum(1 for j in jobs if j.rule_score < sc["min_rule_score"])
    if low:
        dropped["weak keyword match"] = low
    jobs = sorted((j for j in jobs if j.rule_score >= sc["min_rule_score"]), key=lambda j: j.rule_score, reverse=True)
    stats["dropped"] = dict(dropped)

    # 5. AI assessment of the strongest candidates
    to_assess: list[Job] = jobs[: sc["llm_top_n"]]
    stats["ai_assessed"] = 0
    stats["ai_errors"] = 0
    if no_llm:
        log.info("--no-llm: skipping AI assessment")
    elif not secrets.gemini_api_key:
        log.warning("GEMINI_API_KEY not set: ranking by keywords only")
        stats["ai_errors"] = len(to_assess)
    elif to_assess:
        from .llm import GeminiAssessor

        llm_cfg = cfg["llm"]
        models = [secrets.gemini_model] if secrets.gemini_model else llm_cfg["models"]
        assessor = GeminiAssessor(secrets.gemini_api_key, models, profile, llm_cfg["batch_size"], llm_cfg["pause_seconds"])
        stats["ai_assessed"] = assessor.assess(to_assess)
        stats["ai_errors"] = assessor.errors
        if assessor.fatal:
            stats["ai_problem"] = assessor.fatal
        log.info("AI model used: %s", assessor.model_used)

    # 6. Final ranking (AI 'skip' verdicts are dropped)
    for j in jobs:
        final_score(j, boosts.get(j.location_tag, 0))
    ranked = sorted((j for j in jobs if j.ai_verdict != "skip"), key=lambda j: j.final_score, reverse=True)
    digest = [j for j in ranked if j.final_score >= sc["min_final_score"]][: sc["digest_max_jobs"]]

    # 7. Outputs
    out_dir = ROOT / "output"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"jobs_{today}.csv").write_text(to_csv(ranked), encoding="utf-8")
    html = build_html(digest, stats, today)
    subject = subject_line(digest, today)

    if dry_run:
        path = out_dir / f"digest_{today}.html"
        path.write_text(html, encoding="utf-8")
        log.info("Dry run: digest written to %s (%d jobs). Subject: %s", path, len(digest), subject)
    else:
        send_email(secrets, subject, html, to_csv(digest), today)
        # remember everything we spent AI on or sent, so tomorrow only brings new postings
        seen.add([j.key for j in digest] + [j.key for j in to_assess if j.ai_score is not None])
        seen.save()

    log.info("Funnel: %s", {k: v for k, v in stats.items() if k != "dropped"})
    log.info("Dropped: %s", stats["dropped"])
    return 0


def main() -> None:
    p = argparse.ArgumentParser(description="Daily AI job search agent")
    p.add_argument("--dry-run", action="store_true", help="don't send email; write HTML to output/")
    p.add_argument("--no-llm", action="store_true", help="skip Gemini, rank by keywords only")
    p.add_argument("--max-searches", type=int, default=None, help="limit term x location searches (testing)")
    p.add_argument("--ignore-seen", action="store_true", help="include jobs already sent before")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    sys.exit(run(args.dry_run, args.no_llm, args.max_searches, args.ignore_seen))


if __name__ == "__main__":
    main()
