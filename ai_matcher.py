import google.generativeai as genai
import yaml
import logging
import json
import pandas as pd
from typing import List, Dict
from datetime import datetime

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

def load_profile():
    with open("profile.yaml", "r") as f:
        return yaml.safe_load(f)

def setup_gemini():
    config = load_config()
    api_key = config.get("gemini_api_key")
    if not api_key or api_key == "YOUR_GEMINI_API_KEY":
        logging.warning("Gemini API Key not set. AI features disabled.")
        return None
    genai.configure(api_key=api_key)
    return genai.GenerativeModel('gemini-1.5-flash')

def safe_str(value):
    """Safely convert value to string, handling NaN/None."""
    if value is None:
        return ""
    if isinstance(value, float) and str(value) == 'nan':
        return ""
    return str(value)

def analyze_jobs(jobs_df: pd.DataFrame) -> pd.DataFrame:
    """
    Analyzes and normalizes jobs using Gemini AI.
    Returns clean, formatted job data with specific columns.
    """
    model = setup_gemini()
    profile = load_profile()
    
    if not model or jobs_df.empty:
        return jobs_df

    normalized_jobs = []
    
    # Fill missing values
    jobs_df = jobs_df.fillna("")
    jobs_list = jobs_df.to_dict('records')
    
    # Get user skills for matching
    user_skills = profile.get("skills", [])
    
    # Normalization prompt
    prompt_template = """You are a Job Normalization and Formatting Agent.

Your task: Convert raw scraped job postings into a clean, structured format.

Candidate Skills for matching: {user_skills}

Raw Jobs to Normalize:
{jobs_json}

For EACH job, output a JSON object with EXACTLY these fields:
{{
    "job_url": "<original job URL>",
    "job_title": "<clean job title>",
    "company": "<company name>",
    "location": "<location or 'Remote' or 'Not specified'>",
    "experience": "<e.g. '0-1 years', 'Fresher', '2-3 years', or 'Not specified'>",
    "employment_type": "<Full-time/Part-time/Internship/Contract or 'Not specified'>",
    "required_skills": "<max 8 skills, pipe-separated, e.g. 'Python|Java|SQL'>",
    "match_score": <0-100 integer based on skill overlap with candidate>,
    "short_description": "<2-line summary of responsibilities only, no marketing fluff>",
    "is_deal_breaker": <true if requires 3+ years exp or is senior role, else false>
}}

RULES:
- If information is missing, use "Not specified"
- required_skills: extract from description, max 8, pipe-separated
- short_description: max 2 lines, responsibilities only, no emojis
- match_score: based on overlap between job skills and candidate skills
- Remove marketing language and company fluff

Return a JSON array. Return ONLY valid JSON, no explanations."""

    # Batch size
    BATCH_SIZE = 5
    today = datetime.now().strftime("%Y-%m-%d")
    
    for i in range(0, len(jobs_list), BATCH_SIZE):
        batch = jobs_list[i:i+BATCH_SIZE]
        
        # Prepare batch for API
        mini_batch = []
        for job in batch:
            desc = safe_str(job.get("description", ""))[:1500]
            mini_batch.append({
                "job_url": job.get("job_url") or job.get("url") or "",
                "title": safe_str(job.get("title", "")),
                "company": safe_str(job.get("company", "")),
                "location": safe_str(job.get("location", "")),
                "description": desc,
                "site": safe_str(job.get("site", ""))
            })
            
        try:
            prompt = prompt_template.format(
                user_skills=", ".join(user_skills),
                jobs_json=json.dumps(mini_batch, indent=2)
            )
            
            response = model.generate_content(prompt)
            response_text = response.text.strip()
            
            # Clean json block
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()
                
            results = json.loads(response_text)
            
            # Map results back and create normalized jobs
            result_map = {res.get("job_url"): res for res in results}
            
            for job in batch:
                url = job.get("job_url") or job.get("url") or ""
                res = result_map.get(url)
                
                if res and not res.get("is_deal_breaker", False):
                    normalized_jobs.append({
                        "job_title": res.get("job_title", safe_str(job.get("title", ""))),
                        "company": res.get("company", safe_str(job.get("company", ""))),
                        "location": res.get("location", "Not specified"),
                        "experience": res.get("experience", "Not specified"),
                        "employment_type": res.get("employment_type", "Not specified"),
                        "required_skills": res.get("required_skills", "Not specified"),
                        "match_score": res.get("match_score", 0),
                        "short_description": res.get("short_description", ""),
                        "apply_link": url,
                        "source": safe_str(job.get("site", "unknown")),
                        "date_found": today
                    })
                elif res and res.get("is_deal_breaker"):
                    logging.info(f"Filtered out job {url} due to deal breaker.")
                else:
                    # Fallback if AI didn't return this job
                    normalized_jobs.append({
                        "job_title": safe_str(job.get("title", "")),
                        "company": safe_str(job.get("company", "")),
                        "location": safe_str(job.get("location", "Not specified")),
                        "experience": "Not specified",
                        "employment_type": "Not specified",
                        "required_skills": "Not specified",
                        "match_score": 0,
                        "short_description": safe_str(job.get("description", ""))[:200],
                        "apply_link": url,
                        "source": safe_str(job.get("site", "unknown")),
                        "date_found": today
                    })

        except Exception as e:
            logging.error(f"Error normalizing batch {i}: {e}")
            # Fallback: add basic info without AI enhancement
            for job in batch:
                normalized_jobs.append({
                    "job_title": safe_str(job.get("title", "")),
                    "company": safe_str(job.get("company", "")),
                    "location": safe_str(job.get("location", "Not specified")),
                    "experience": "Not specified",
                    "employment_type": "Not specified",
                    "required_skills": "Not specified",
                    "match_score": 0,
                    "short_description": safe_str(job.get("description", ""))[:200],
                    "apply_link": job.get("job_url") or job.get("url") or "",
                    "source": safe_str(job.get("site", "unknown")),
                    "date_found": today
                })

    result_df = pd.DataFrame(normalized_jobs)
    
    # Sort by match_score descending
    if not result_df.empty and "match_score" in result_df.columns:
        result_df = result_df.sort_values("match_score", ascending=False)
    
    return result_df
