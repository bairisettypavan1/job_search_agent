# AI Job Search Agent

A daily agent that finds **new** job postings matching my resume (GenAI / Python / .NET, 0-2 yrs),
ranks them with a keyword pre-filter plus a Gemini assessment, and emails me a ready-to-apply digest
every morning at ~9:00 AM IST. It runs on GitHub Actions, so nothing has to be started by hand.

Each job in the email has:
- a fit score (0-100) and a one-line reason
- my matching skills and the gaps the job asks for
- a **tailored, ready-to-paste pitch** for the application / recruiter message, built from my real projects
- a direct **Apply** link (the company careers page when available)

## How it works

```
 GitHub Actions cron (08:45 IST)
        │
        ▼
 scrape.py     LinkedIn + Indeed via JobSpy · 10 role queries × {Hyderabad, Remote-India} · last 36h
        │
        ▼
 filters.py    dedupe across sites → drop senior/lead/manager titles → keep Hyderabad / Remote-India only
               → drop jobs whose minimum experience > 2 yrs (regex over description / structured field)
        │
        ▼
 storage.py    drop jobs already emailed on an earlier day (seen-jobs memory, kept in the Actions cache)
        │
        ▼
 scoring.py    weighted skill-keyword score from profile.yaml (core ×3, strong ×2, familiar ×1) + title bonus
        │      top 30 only ──►  llm.py   Gemini, structured JSON output (Pydantic schema):
        │                                 fit_score, verdict, reason, missing_skills, years_required, pitch
        ▼
 final score = 0.7·AI + 0.3·keywords + location priority (Hyderabad +8)  → drop "skip" verdicts
        │
        ▼
 notify.py     mobile-friendly HTML email (top 20) + CSV attachment via Gmail SMTP
```

Design choices:
- **Hard filters run before the AI.** They're free and deterministic, and they still work if the AI is down;
  in that case the email says so and ranks by keywords only, instead of quietly scoring every job 0.
- **The AI only sees the top ~30 candidates per day**, which keeps the run inside Gemini's free tier.
- **No automated applying.** Bot-submitting on LinkedIn/Indeed/Naukri breaks their terms and gets accounts
  banned. The agent does the searching, screening and writing; I click Apply.

## Setup

1. **Secrets** in the repo → Settings → Secrets and variables → Actions:
   `GEMINI_API_KEY`, `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` (a Gmail *App Password*), `RECIPIENT_EMAIL`.
2. Edit `profile.yaml` (resume text + weighted skills) and `config.yaml` (roles, locations, thresholds).
3. Actions tab → *Daily job digest* → **Run workflow** to test it. After that it runs every morning.

Local run:
```bash
python -m venv env && env\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # fill in the keys
python -m agent.main --dry-run            # writes output/digest_<date>.html, no email
python -m agent.main --dry-run --no-llm --max-searches 2   # quick smoke test
python -m pytest -q
```

## Project layout

```
agent/
  main.py      pipeline + CLI flags
  scrape.py    JobSpy scraping (per-site isolation: one blocked site never stops the run)
  filters.py   dedupe, seniority/location/experience filters
  scoring.py   weighted keyword scorer, final blend
  llm.py       Gemini structured assessment with retries + model fallback
  storage.py   seen-jobs memory (only new postings get emailed)
  notify.py    HTML digest, CSV, Gmail SMTP
config.yaml    search + thresholds (no secrets)
profile.yaml   resume + weighted skills
tests/         pytest suite (filters, experience parsing, skill matching, scoring)
.github/workflows/daily-digest.yml
```

## Known limitations

- Naukri now requires a reCAPTCHA for API access, so it is not scraped.
- LinkedIn sometimes rate-limits cloud IPs; failed searches are logged and the run continues with the other site.
- Experience parsing is regex-based; the AI's `years_required` fills in when the regex finds nothing.

## Author

**Bairisetty Pavan** · [GitHub](https://github.com/bairisettypavan1)
