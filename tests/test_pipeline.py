import math

import pytest

from agent.config import load_yaml
from agent.filters import apply_filters, classify_location, dedupe, min_years_required
from agent.models import Job, clean
from agent.scoring import RuleScorer, final_score

FILTERS = load_yaml("config.yaml")["filters"]
PROFILE = load_yaml("profile.yaml")


def job(**kw) -> Job:
    base = dict(title="Python Developer", company="Acme", location="Hyderabad, Telangana, India",
                site="linkedin", url="https://x/1", search_location="Hyderabad")
    base.update(kw)
    return Job(**base)


def test_clean_handles_nan_and_none():  # regression for the old crash.log TypeError
    assert clean(math.nan) == "" and clean(None) == "" and clean("nan") == "" and clean(" a ") == "a"


@pytest.mark.parametrize("text,expected", [
    ("Requires 3+ years of experience in Python", 3),
    ("Experience: 0-2 years", 0),
    ("2 to 4 yrs exp with FastAPI. 5+ years experience preferred", 2),
    ("We are a company with 30 years of history", None),
    ("Fresh graduates welcome", None),
])
def test_min_years(text, expected):
    assert min_years_required(job(description=text)) == expected


def test_naukri_experience_range_wins():
    assert min_years_required(job(experience_text="3-6 Yrs", description="0-1 years experience")) == 3


@pytest.mark.parametrize("loc,remote,search,expected", [
    ("Hyderabad, Telangana, India", False, "Hyderabad", "Hyderabad"),
    ("Gachibowli", False, "Hyderabad", "Hyderabad"),
    ("India", False, "Hyderabad", "Hyderabad"),
    ("TS, IN", False, "Hyderabad", "Hyderabad"),
    ("KA, IN", False, "Hyderabad", None),
    ("IN", True, "Remote (India)", "Remote (India)"),
    ("Pune, Maharashtra, India", False, "Remote (India)", None),
    ("Bengaluru, India", True, "Remote (India)", "Remote (India)"),
    ("Remote", False, "Remote (India)", "Remote (India)"),
    ("Changsha, Hunan, China", True, "Remote (India)", None),
    ("London, UK (Remote)", False, "Remote (India)", None),
])
def test_location(loc, remote, search, expected):
    assert classify_location(job(location=loc, is_remote=remote, search_location=search), FILTERS) == expected


def test_filters_drop_senior_and_experienced():
    jobs = [
        job(title="Senior Python Developer", url="1"),
        job(title="Sr. .NET Developer", url="2"),
        job(title="AI Engineer", description="Minimum 5 years of experience", url="3"),
        job(title="GenAI Engineer", description="0-2 years experience with LangChain", url="4"),
    ]
    kept, dropped = apply_filters(jobs, FILTERS)
    assert [j.title for j in kept] == ["GenAI Engineer"]
    assert dropped["seniority/excluded title"] == 2 and dropped["experience"] == 1


def test_dedupe_keeps_richest_copy():
    a = job(site="indeed", description="short")
    b = job(site="naukri", title="python developer ", company="ACME", description="much longer description")
    assert dedupe([a, b]) == [b]


def test_skill_matching_special_tokens():
    s = RuleScorer(PROFILE)
    j = job(title="Associate Software Engineer",
            description="Work with C#, ASP.NET Core and .NET 8. JavaScript a plus. RAG pipelines using LangChain.")
    s.score(j)
    assert {"C#", "ASP.NET Core", ".NET", "JavaScript", "RAG", "LangChain"} <= set(j.matched_skills)
    assert "Java" not in j.matched_skills  # "JavaScript" must not count as Java
    assert j.rule_score >= 80


def test_irrelevant_job_scores_low():
    j = job(title="Mechanical Design Engineer", description="AutoCAD, SolidWorks, GD&T")
    RuleScorer(PROFILE).score(j)
    assert j.rule_score < 25


def test_final_score_blends_ai_and_boost():
    j = job()
    j.rule_score, j.ai_score = 60, 90
    assert final_score(j, 8) == 89  # 0.7*90 + 0.3*60 = 81 + 8
