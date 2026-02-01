# 🔍 AI-Powered Job Search Agent

An intelligent, automated job search agent that scrapes job postings from multiple platforms, uses **Google Gemini AI** to analyze and match jobs to your profile, and sends beautifully formatted email alerts with personalized match scores.

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![AI](https://img.shields.io/badge/AI-Gemini%201.5-orange?logo=google)
![Status](https://img.shields.io/badge/Status-Active-success)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🌐 **Multi-Platform Scraping** | Aggregates jobs from LinkedIn, Indeed, and Naukri simultaneously |
| 🤖 **AI-Powered Matching** | Uses Google Gemini 1.5 Flash to analyze job descriptions and compute personalized match scores |
| 📊 **Smart Filtering** | Automatically filters out senior roles and jobs requiring 3+ years experience |
| 📧 **Beautiful Email Alerts** | Sends professionally designed HTML emails with color-coded match scores |
| ⚙️ **Fully Configurable** | YAML-based configuration for search terms, locations, and preferences |
| 🎯 **Profile-Based Scoring** | Matches jobs against your skills, preferred roles, and deal-breakers |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Job Search Agent                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐   │
│  │  profile.yaml │    │  config.yaml  │    │   requirements.txt   │   │
│  │  (User Skills)│    │  (Settings)   │    │   (Dependencies)     │   │
│  └──────┬───────┘    └──────┬───────┘    └──────────────────────┘   │
│         │                   │                                        │
│         ▼                   ▼                                        │
│  ┌──────────────────────────────────────┐                           │
│  │            searcher.py                │                           │
│  │    (Orchestrator & Job Scraper)       │                           │
│  │  • Loads config & profile             │                           │
│  │  • Scrapes LinkedIn, Indeed, Naukri   │                           │
│  │  • Deduplicates results               │                           │
│  └──────────────┬───────────────────────┘                           │
│                 │                                                    │
│                 ▼                                                    │
│  ┌──────────────────────────────────────┐                           │
│  │           ai_matcher.py               │                           │
│  │      (Gemini AI Analysis Engine)      │                           │
│  │  • Normalizes job data                │                           │
│  │  • Extracts skills & requirements     │                           │
│  │  • Computes match scores (0-100)      │                           │
│  │  • Filters deal-breaker jobs          │                           │
│  └──────────────┬───────────────────────┘                           │
│                 │                                                    │
│                 ▼                                                    │
│  ┌──────────────────────────────────────┐                           │
│  │         email_notifier.py             │                           │
│  │      (Email Alert System)             │                           │
│  │  • Generates HTML email template      │                           │
│  │  • Color-coded match score badges     │                           │
│  │  • Sends via SMTP (Gmail)             │                           │
│  └──────────────────────────────────────┘                           │
│                                                                      │
│  Output: jobs_found.csv + Email Alert                               │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Category | Technologies |
|----------|-------------|
| **Language** | Python 3.12 |
| **AI/ML** | Google Gemini 1.5 Flash API |
| **Web Scraping** | JobSpy (multi-platform job aggregator) |
| **Data Processing** | Pandas |
| **Email** | SMTP, SSL/TLS, HTML Templates |
| **Configuration** | YAML |

---

## 📁 Project Structure

```
job_search_agent/
├── searcher.py          # Main orchestrator & job scraper
├── ai_matcher.py        # Gemini AI integration for job analysis
├── email_notifier.py    # HTML email alert generator
├── profile.yaml         # User profile (skills, preferences)
├── config.yaml          # Search settings & API keys
├── requirements.txt     # Python dependencies
├── jobs_found.csv       # Output: all matched jobs
└── run_agent.bat        # Windows batch runner
```

---

## 🚀 How It Works

### 1️⃣ Job Scraping
The agent searches multiple job platforms in parallel:
- **LinkedIn** - Professional network jobs
- **Indeed** - General job board
- **Naukri** - India-focused job portal

### 2️⃣ AI Analysis (Gemini 1.5 Flash)
Each job is processed through Gemini AI to:
- **Extract** required skills from job descriptions
- **Normalize** inconsistent data formats
- **Compute** a match score (0-100) based on skill overlap
- **Filter** jobs with deal-breakers (3+ years exp, senior roles)

### 3️⃣ Email Notification
Results are compiled into a professional HTML email featuring:
- Color-coded match scores (🟢 70+, 🟡 40-69, 🔴 <40)
- Direct "Apply" buttons for each job
- Job details: title, company, location, skills, description

---

## 📊 Sample Output

| Match | Job Title | Company | Location | Skills |
|-------|-----------|---------|----------|--------|
| 🟢 85 | Python Developer | TechCorp | Hyderabad | Python, Django, SQL |
| 🟢 72 | ML Engineer | AI Labs | Remote | Python, ML, TensorFlow |
| 🟡 55 | Full Stack Dev | StartupX | Bangalore | React, Node, MongoDB |

---

## ⚙️ Configuration

### profile.yaml - Your Skills & Preferences
```yaml
name: "Your Name"
skills:
  - Python
  - Machine Learning
  - Data Science
  - JavaScript
  - React

preferred_roles:
  - Software Engineer (Entry-Level)
  - Junior AI Engineer
  - Data Analyst

deal_breakers:
  - "Requires more than 2 years of experience"
  - "Senior-only roles"
```

### config.yaml - Search Settings
```yaml
search_terms:
  - "Python Developer"
  - "Software Engineer"
  - "AI Engineer"

locations:
  - "Remote"
  - "Hyderabad, India"
  - "Bangalore, India"

scraping:
  sites: [linkedin, indeed, naukri]
  results_per_search: 10
```

---

## 🔧 Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/job-search-agent.git
cd job-search-agent

# Install dependencies
pip install -r requirements.txt

# Configure your profile
# Edit profile.yaml with your skills
# Edit config.yaml with your Gemini API key and email settings

# Run the agent
python searcher.py
```

---

## 📈 Performance Metrics

- **Jobs Scraped:** 1800+ per run
- **Platforms Covered:** 3 (LinkedIn, Indeed, Naukri)
- **AI Processing:** ~5 jobs/batch with Gemini 1.5 Flash
- **Email Delivery:** Instant via Gmail SMTP

---

## 🎯 Key Technical Highlights

1. **Asynchronous Multi-Source Scraping** - Efficiently aggregates jobs from 3 platforms with rate limiting to avoid blocks

2. **LLM-Powered Job Normalization** - Uses Gemini AI to standardize inconsistent job data and extract structured information

3. **Intelligent Skill Matching** - Computes similarity scores between candidate skills and job requirements

4. **Deal-Breaker Detection** - AI automatically filters out unsuitable jobs (senior roles, high experience requirements)

5. **Responsive HTML Email Templates** - Professional, mobile-friendly email design with direct apply links

---

## 📝 License

MIT License - Feel free to use and modify!

---

## 👨‍💻 Author

**Bairisetty Pavan**
- Focus: AI/ML, Full-Stack Development, Data Science
- Skills: Python, Machine Learning, React, Cloud Computing

---

*Built with ❤️ and AI*
