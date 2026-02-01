import yaml
import logging
import pandas as pd
import time
from jobspy import scrape_jobs

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def load_config():
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)

def load_profile():
    with open("profile.yaml", "r") as f:
        return yaml.safe_load(f)

def search_jobs():
    config = load_config()
    profile = load_profile()
    
    # Use skills from profile + config search terms (deduplicated)
    base_terms = config.get("search_terms", [])
    skills = profile.get("skills", [])
    # Combine: simple strategy - search for generic roles + skill based roles
    # For now, let's just append key skills to "Developer" or "Engineer" to make search terms, 
    # or just use the raw skills if they are role-like (e.g. "Python").
    # A simple robust way is just using the configured search terms, BUT the user asked to match skills.
    # Let's add skills as search terms directly.
    search_terms = list(set(base_terms + skills))
    
    locations = config.get("locations", ["Hyderabad, India"])
    
    # Get scraping settings from config
    scraping_config = config.get("scraping", {})
    sites = scraping_config.get("sites", ["linkedin", "indeed", "naukri"])
    delay = scraping_config.get("delay_between_searches", 2)
    results_per_search = scraping_config.get("results_per_search", 10)
    
    all_jobs = pd.DataFrame()

    logging.info(f"Starting job search for: {search_terms} in {locations}")
    logging.info(f"Using job sites: {sites}")

    for term in search_terms:
        for location in locations:
            logging.info(f"Searching for {term} in {location}...")
            try:
                jobs = scrape_jobs(
                    site_name=sites,
                    search_term=term,
                    location=location,
                    results_wanted=results_per_search,
                    hours_old=24,
                    country_indeed='India'
                )
                
                if not jobs.empty:
                    logging.info(f"Found {len(jobs)} jobs for {term} in {location}")
                    all_jobs = pd.concat([all_jobs, jobs], ignore_index=True)
                else:
                    logging.info(f"No jobs found for {term} in {location}")
                    
            except Exception as e:
                logging.error(f"Error scraping {term} in {location}: {e}")
            
            # Add delay between searches to avoid rate limiting
            time.sleep(delay)

    # Deduplicate
    if not all_jobs.empty:
        # Some jobspy versions return different columns, ensure we drop duplicates by URL or unique keys if available
        # Common columns: job_url, title, company, location
        
        # jobspy might return 'job_url' or 'url'
        url_col = 'job_url' if 'job_url' in all_jobs.columns else 'url'
        
        if url_col in all_jobs.columns:
            all_jobs = all_jobs.drop_duplicates(subset=[url_col])
        
        logging.info(f"Total raw jobs found: {len(all_jobs)}")
        
        # AI Analysis
        logging.info("Running AI Analysis on jobs...")
        from ai_matcher import analyze_jobs
        all_jobs = analyze_jobs(all_jobs)
        logging.info(f"Jobs after AI filtering: {len(all_jobs)}")
        
        # Save to CSV
        all_jobs.to_csv("jobs_found.csv", index=False)
        
        # Email Alert
        logging.info("Sending Email Alert...")
        from email_notifier import send_email_alert
        send_email_alert(all_jobs)

        return all_jobs
    else:
        logging.warning("No jobs found in total.")
        return pd.DataFrame()

if __name__ == "__main__":
    import traceback
    try:
        search_jobs()
    except Exception:
        with open("crash.log", "w") as f:
            f.write(traceback.format_exc())
        logging.error("Program crashed. See crash.log for details.")

