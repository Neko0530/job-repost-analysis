# Job Repost Analysis (Python + SQL)

**Question:** how often do companies repost the *same* job again and again, and
what percentage of all postings are reposts?

Uses **live** job data from the **Adzuna API** (India), stores it in a local
**SQLite** database, and runs **SQL** to measure reposting.

## How a "repost" is defined

Each posting gets a **signature** = `company | job title | city` (cleaned and
lowercased). A **repost** is the same signature appearing in more than one
posting (different Adzuna posting IDs). From that:

- **Overall repost %** = (postings − unique jobs) ÷ postings
- **Per-company repost %** = how much of a company's volume is repeats
- **% of companies** that repost at least one job
- The **most-reposted** individual jobs

> Reposting is best measured **over time**. The database keeps every posting ID
> (append-only), so running `main.py` on a schedule (daily/weekly) builds history
> and the repost numbers get more accurate. A single run still catches jobs that
> are currently duplicated.

## Setup

1. **Get a free Adzuna API key** — https://developer.adzuna.com (instant, no card).
   You'll get an **App ID** and **App Key**.
2. **Create `adzuna_keys.json`** next to `main.py` (copy `adzuna_keys.example.json`):
   ```json
   { "app_id": "YOUR_APP_ID", "app_key": "YOUR_APP_KEY" }
   ```
   This file is git-ignored, so your keys never get committed.
3. **Install and run** (VS Code terminal):
   ```bash
   pip install -r requirements.txt
   python main.py
   ```

## Outputs

- Console: overall repost rate, top reposting companies, most-reposted jobs
- `jobs.db` — the SQLite database (open it with the VS Code SQLite extension)
- `repost_rates.png` — bar chart of the top reposting companies
- `postings.csv` — flat export for **Power BI** (see `POWERBI_GUIDE.md`)

## Power BI version

`POWERBI_GUIDE.md` walks through building the same analysis as an interactive
Power BI report: load `postings.csv`, create the DAX measures (Repost %, Reposts,
% Companies Reposting), and build the KPI cards, the top-reposters bar chart, and
the detail tables.

## What it searches

Edit the top of `main.py` to change the search:
```python
ROLES  = ["data scientist", "machine learning engineer", "data analyst"]
CITIES = ["Mumbai", "Chennai", "Bengaluru"]
PAGES  = 2          # 50 results per page, per role+city
COUNTRY = "in"
```
Each run uses `len(ROLES) * len(CITIES) * PAGES` API calls — the default is 18,
well within Adzuna's free tier (~1,000 calls/month).

## Ideas to extend

- Run it daily (Windows Task Scheduler) to build a real time-series of reposts.
- Add **fuzzy title matching** so "Data Scientist" and "Sr. Data Scientist" count
  as the same job.
- Measure **average days between reposts** of the same signature.

Data courtesy of the Adzuna API.
