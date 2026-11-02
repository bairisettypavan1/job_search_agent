"""Builds the mobile-friendly morning digest and sends it through Gmail SMTP."""
from __future__ import annotations

import csv
import io
import logging
import smtplib
import ssl
from datetime import date
from email.message import EmailMessage
from html import escape

from .config import Secrets
from .models import Job

log = logging.getLogger(__name__)

CSV_FIELDS = ["final_score", "ai_score", "rule_score", "title", "company", "location_tag", "location", "min_years", "ai_verdict",
              "ai_reason", "missing_skills", "matched_skills", "pitch", "apply_url", "url", "site", "date_posted"]


def _badge_color(score: int) -> str:
    return "#188038" if score >= 75 else "#b06000" if score >= 60 else "#5f6368"


def _card(job: Job, rank: int) -> str:
    e = escape
    years = "Not stated" if job.min_years is None else f"{job.min_years}+ yrs"
    skills = ", ".join(job.matched_skills[:8]) or "-"
    gaps = ", ".join(job.missing_skills) or "None flagged"
    reason = job.ai_reason or "Keyword match only (AI assessment unavailable)."
    pitch_html = ""
    if job.pitch:
        pitch_html = (
            '<div style="margin-top:10px;padding:10px 12px;background:#f1f3f4;border-radius:6px;'
            'font-size:13px;line-height:1.5;color:#202124">'
            f'<b style="font-size:12px;color:#5f6368">READY-TO-PASTE PITCH</b><br>{e(job.pitch)}</div>'
        )
    alt_link = ""
    if job.direct_url and job.direct_url != job.url:
        alt_link = f' &nbsp;<a href="{e(job.url)}" style="font-size:12px;color:#1a73e8">view on {e(job.site)}</a>'
    return f"""
<div style="border:1px solid #dadce0;border-radius:10px;padding:14px 16px;margin:0 0 14px">
  <div style="font-size:12px;color:#5f6368">#{rank} &middot; {e(job.location_tag)} &middot; {e(job.site)}</div>
  <div style="margin:4px 0 2px">
    <span style="display:inline-block;background:{_badge_color(job.final_score)};color:#fff;border-radius:12px;
      padding:2px 9px;font-weight:bold;font-size:13px;margin-right:6px">{job.final_score}%</span>
    <b style="font-size:16px;color:#202124">{e(job.title)}</b>
  </div>
  <div style="font-size:14px;color:#3c4043">{e(job.company)} &mdash; {e(job.location or job.location_tag)}</div>
  <div style="font-size:13px;color:#3c4043;margin-top:8px">{e(reason)}</div>
  <div style="font-size:12px;color:#5f6368;margin-top:6px">
    <b>Experience:</b> {e(years)} &nbsp;|&nbsp; <b>Your matching skills:</b> {e(skills)}<br>
    <b>Gaps:</b> {e(gaps)}
  </div>
  {pitch_html}
  <div style="margin-top:12px">
    <a href="{e(job.apply_url)}" style="background:#1a73e8;color:#fff;text-decoration:none;padding:8px 18px;
      border-radius:6px;font-size:14px;font-weight:bold">Apply</a>{alt_link}
  </div>
</div>"""


def build_html(jobs: list[Job], stats: dict[str, object], today: date) -> str:
    warning = ""
    if stats.get("ai_problem"):
        warning = ('<p style="background:#fce8e6;padding:8px 12px;border-radius:6px;font-size:13px">'
                   '⚠️ AI scoring is OFF: the Gemini API rejected the key (billing/permission). Jobs are ranked by '
                   f'keyword match only.<br><span style="color:#5f6368">{escape(str(stats["ai_problem"])[:160])}</span></p>')
    elif stats.get("ai_errors"):
        warning = (f'<p style="background:#fef7e0;padding:8px 12px;border-radius:6px;font-size:13px">'
                   f'⚠️ AI assessment failed for {stats["ai_errors"]} batch(es)/job(s); those jobs are ranked by '
                   f'keyword match only.</p>')
    if jobs:
        body = "".join(_card(j, i) for i, j in enumerate(jobs, 1))
    else:
        body = '<p style="font-size:14px">No new matching jobs today. The agent will look again tomorrow.</p>'
    funnel = (f'Scraped {stats.get("scraped", 0)} &rarr; unique {stats.get("unique", 0)} &rarr; passed filters '
              f'{stats.get("filtered", 0)} &rarr; new {stats.get("new", 0)} &rarr; AI-assessed '
              f'{stats.get("ai_assessed", 0)} &rarr; sent {len(jobs)}')
    return f"""<!doctype html><html><body style="margin:0;background:#f8f9fa;font-family:Arial,Helvetica,sans-serif">
<div style="max-width:640px;margin:0 auto;background:#fff;padding:20px 16px">
  <h2 style="margin:0 0 4px;font-size:20px;color:#202124">☀️ Your job matches &middot; {today:%a %d %b %Y}</h2>
  <p style="margin:0 0 16px;color:#5f6368;font-size:13px">Hyderabad first, then Remote (India). Ranked by fit with your
    GenAI / Python / .NET profile. Only postings you haven't been sent before.</p>
  {warning}{body}
  <p style="color:#80868b;font-size:11px;margin-top:20px">{funnel}<br>Dropped: {escape(str(stats.get("dropped", {})))}
    <br>Full list attached as CSV.</p>
</div></body></html>"""


def to_csv(jobs: list[Job]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS)
    w.writeheader()
    for j in jobs:
        w.writerow({f: (", ".join(v) if isinstance(v := getattr(j, f), list) else v) for f in CSV_FIELDS})
    return buf.getvalue()


def subject_line(jobs: list[Job], today: date) -> str:
    if not jobs:
        return f"Job digest {today:%d %b}: no new matches today"
    top = jobs[0]
    return f"Job digest {today:%d %b}: {len(jobs)} new matches - top: {top.title} @ {top.company} ({top.final_score}%)"


def send_email(secrets: Secrets, subject: str, html: str, csv_text: str, today: date) -> None:
    if not (secrets.gmail_address and secrets.gmail_app_password and secrets.recipient_email):
        raise RuntimeError("Email not configured: set GMAIL_ADDRESS, GMAIL_APP_PASSWORD (and RECIPIENT_EMAIL).")
    msg = EmailMessage()
    msg["From"] = secrets.gmail_address
    msg["To"] = secrets.recipient_email
    msg["Subject"] = subject
    msg.set_content("Your daily job digest needs an HTML-capable mail client.")
    msg.add_alternative(html, subtype="html")
    msg.add_attachment(csv_text.encode("utf-8"), maintype="text", subtype="csv", filename=f"jobs_{today}.csv")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as server:
        server.login(secrets.gmail_address, secrets.gmail_app_password)
        server.send_message(msg)
    log.info("Digest emailed to %s", secrets.recipient_email)
