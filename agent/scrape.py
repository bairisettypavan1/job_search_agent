from __future__ import annotations

import logging
import time
from typing import Any

import pandas as pd
from jobspy import scrape_jobs

from .models import Job, clean

log = logging.getLogger(__name__)


def _row_to_job(row: dict[str, Any], search_location: str) -> Job | None:
    url = clean(row.get("job_url")) or clean(row.get("url"))
    title = clean(row.get("title"))
    if not url or not title:
        return None
    remote = row.get("is_remote")
    return Job(
        title=title,
        company=clean(row.get("company")),
        location=clean(row.get("location")),
        site=clean(row.get("site")),
        url=url,
        direct_url=clean(row.get("job_url_direct")),
        description=clean(row.get("description")),
        is_remote=bool(remote) if clean(remote) else False,
        date_posted=clean(row.get("date_posted")),
        experience_text=clean(row.get("experience_range")),
        search_location=search_location,
    )


def _scrape_one(site: str, term: str, loc: dict[str, Any], cfg: dict[str, Any]) -> pd.DataFrame:
    kwargs: dict[str, Any] = dict(
        site_name=[site],
        search_term=term,
        location=loc["query"],
        results_wanted=cfg.get("results_per_search", 15),
        country_indeed="India",
        description_format="markdown",
        linkedin_fetch_description=True,  # without this LinkedIn rows have no description
        verbose=0,
    )
    remote = bool(loc.get("remote"))
    # Indeed can't combine hours_old with is_remote; repeats are removed later by the seen-store.
    if remote:
        kwargs["is_remote"] = True
    if not (site == "indeed" and remote):
        kwargs["hours_old"] = cfg.get("hours_old", 36)
    return scrape_jobs(**kwargs)


def scrape_all(cfg: dict[str, Any], max_searches: int | None = None) -> tuple[list[Job], dict[str, int]]:
    """Run every (term x location x site) search. One failing site never stops the others."""
    combos = [(term, loc) for loc in cfg["locations"] for term in cfg["terms"]]
    if max_searches:
        combos = combos[:max_searches]

    jobs: list[Job] = []
    stats = {"searches": 0, "failed_searches": 0}
    for i, (term, loc) in enumerate(combos, 1):
        for site in cfg["sites"]:
            stats["searches"] += 1
            try:
                df = _scrape_one(site, term, loc, cfg)
            except Exception as e:  # network blocks, 429s, site layout changes
                stats["failed_searches"] += 1
                log.warning("  %s failed for %r @ %s: %s", site, term, loc["name"], str(e)[:200])
                continue
            found = [j for r in df.to_dict("records") if (j := _row_to_job(r, loc["name"]))]
            jobs.extend(found)
            log.info("[%d/%d] %-9s %-28s @ %-15s -> %d", i, len(combos), site, term, loc["name"], len(found))
        time.sleep(cfg.get("delay_seconds", 3))
    return jobs, stats
