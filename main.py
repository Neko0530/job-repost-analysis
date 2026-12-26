"""
Job Repost Analysis (Python + SQL).

Question: how often do companies repost the SAME job again and again,
and what percentage of postings are reposts?

A "repost" = the same signature (company + job title + city) appearing in more
than one posting (different posting IDs). The pipeline:

    GET jobs (live Adzuna India API)
      -> clean + build a signature for each posting
      -> store in SQLite (append across runs, keyed by posting ID)
      -> SQL analysis: overall repost %, per-company repost %, worst offenders
      -> bar chart of the top reposting companies

Run:  python main.py
Needs a free Adzuna key in adzuna_keys.json (see README).
"""
import json
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
DB = HERE / "jobs.db"
KEYS_FILE = HERE / "adzuna_keys.json"   # {"app_id": "...", "app_key": "..."}

# What to search on Adzuna (India).
ROLES = ["data scientist", "machine learning engineer", "data analyst"]
CITIES = ["Mumbai", "Chennai", "Bengaluru"]
PAGES = 2                                # pages per role+city (50 results each)
COUNTRY = "in"


# ---------------------------------------------------------------- normalise
def signature(company, title, city):
    """A job's identity for repost detection: company | title | city, cleaned."""
    def clean(s):
        return re.sub(r"\s+", " ", str(s).strip().lower())
    return f"{clean(company)} | {clean(title)} | {clean(city)}"


# ---------------------------------------------------------------- 1. EXTRACT
def fetch_adzuna(app_id, app_key):
    rows = []
    for role in ROLES:
        for city in CITIES:
            for page in range(1, PAGES + 1):
                params = urllib.parse.urlencode({
                    "app_id": app_id, "app_key": app_key,
                    "what": role, "where": city,
                    "results_per_page": 50, "content-type": "application/json",
                })
                url = f"https://api.adzuna.com/v1/api/jobs/{COUNTRY}/search/{page}?{params}"
                with urllib.request.urlopen(url, timeout=30) as resp:
                    data = json.load(resp)
                for r in data.get("results", []):
                    rows.append({
                        "id": str(r.get("id")),
                        "company": (r.get("company") or {}).get("display_name", "Unknown"),
                        "title": r.get("title", ""),
                        "city": city,
                        "created": (r.get("created") or "")[:10],
                    })
    print(f"  [extract] fetched {len(rows)} postings from Adzuna")
    return rows


def get_data():
    if not KEYS_FILE.exists():
        sys.exit(
            "\nNo adzuna_keys.json found.\n"
            "1. Get a free key at https://developer.adzuna.com (instant, no card).\n"
            '2. Create adzuna_keys.json next to main.py:\n'
            '   {"app_id": "YOUR_APP_ID", "app_key": "YOUR_APP_KEY"}\n'
            "3. Run again: python main.py\n")
    keys = json.loads(KEYS_FILE.read_text())
    return fetch_adzuna(keys["app_id"], keys["app_key"])


# ---------------------------------------------------------------- 2. TRANSFORM
def to_table(rows):
    df = pd.DataFrame(rows)
    df = df[df["id"].notna() & (df["id"] != "None")].drop_duplicates(subset=["id"])
    df["signature"] = [signature(c, t, ci) for c, t, ci in
                       zip(df["company"], df["title"], df["city"])]
    df["run_date"] = date.today().isoformat()
    print(f"  [transform] {len(df)} unique postings")
    return df


# ---------------------------------------------------------------- 3. LOAD
def save_to_sql(df):
    conn = sqlite3.connect(DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS postings (
            id        TEXT PRIMARY KEY,
            company   TEXT,
            title     TEXT,
            city      TEXT,
            created   TEXT,
            signature TEXT,
            run_date  TEXT
        )""")
    # INSERT OR IGNORE: a posting ID is stored once. New postings with the same
    # signature but a new ID are the reposts we want to count.
    conn.executemany(
        "INSERT OR IGNORE INTO postings VALUES (:id,:company,:title,:city,:created,:signature,:run_date)",
        df.to_dict("records"))
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM postings").fetchone()[0]
    conn.close()
    print(f"  [load] database now holds {total} postings")


# ---------------------------------------------------------------- 3b. EXPORT for Power BI
def export_csv():
    conn = sqlite3.connect(DB)
    df = pd.read_sql("SELECT * FROM postings", conn)
    conn.close()
    out = HERE / "postings.csv"
    df.to_csv(out, index=False, encoding="utf-8")
    print(f"  [export] wrote {out.name} for Power BI ({len(df)} rows)")


# ---------------------------------------------------------------- 4. ANALYSE
def analyse():
    conn = sqlite3.connect(DB)

    overall = pd.read_sql("""
        SELECT COUNT(*) AS postings,
               COUNT(DISTINCT signature) AS unique_jobs,
               COUNT(*) - COUNT(DISTINCT signature) AS reposts
        FROM postings""", conn)
    postings = int(overall.loc[0, "postings"])
    reposts = int(overall.loc[0, "reposts"])
    repost_pct = round(100 * reposts / postings, 1) if postings else 0
    print("\n=== OVERALL ===")
    print(overall.to_string(index=False))
    print(f"Repost rate: {repost_pct}% of postings are reposts of a job already seen.")

    # Per-company repost percentage (only companies with 3+ postings, for fairness).
    per_company = pd.read_sql("""
        SELECT company,
               COUNT(*)                   AS postings,
               COUNT(DISTINCT signature)  AS unique_jobs,
               COUNT(*) - COUNT(DISTINCT signature) AS reposts,
               ROUND(100.0 * (COUNT(*) - COUNT(DISTINCT signature)) / COUNT(*), 1) AS repost_pct
        FROM postings
        GROUP BY company
        HAVING COUNT(*) >= 3
        ORDER BY repost_pct DESC, reposts DESC
        LIMIT 15""", conn)
    print("\n=== TOP REPOSTING COMPANIES (3+ postings) ===")
    print(per_company.to_string(index=False))

    # What share of companies repost at least one job?
    companies = pd.read_sql("""
        WITH c AS (
            SELECT company, COUNT(*) - COUNT(DISTINCT signature) AS reposts
            FROM postings GROUP BY company)
        SELECT COUNT(*) AS companies,
               SUM(CASE WHEN reposts > 0 THEN 1 ELSE 0 END) AS reposting_companies
        FROM c""", conn)
    tot_c = int(companies.loc[0, "companies"])
    rep_c = int(companies.loc[0, "reposting_companies"])
    print(f"\n{rep_c} of {tot_c} companies ({round(100*rep_c/tot_c,1)}%) repost at least one job.")

    # The single most-reposted jobs.
    most = pd.read_sql("""
        SELECT company, title, city, COUNT(*) AS times_posted
        FROM postings
        GROUP BY signature
        ORDER BY times_posted DESC
        LIMIT 10""", conn)
    print("\n=== MOST-REPOSTED INDIVIDUAL JOBS ===")
    print(most.to_string(index=False))

    conn.close()
    return per_company


# ---------------------------------------------------------------- 5. CHART
def make_chart(per_company):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n(matplotlib not installed - skipping chart. Run: pip install matplotlib)")
        return
    if per_company.empty:
        return
    top = per_company.head(10).iloc[::-1]
    plt.figure(figsize=(10, 6))
    plt.barh(top["company"], top["repost_pct"], color="#c0392b")
    plt.xlabel("Repost rate (% of postings that are repeats)")
    plt.title("Companies that repost the same job the most")
    for y, v in enumerate(top["repost_pct"]):
        plt.text(v + 0.5, y, f"{v}%", va="center")
    plt.tight_layout()
    plt.savefig(HERE / "repost_rates.png", dpi=120)
    print("\nSaved chart: repost_rates.png")


# ---------------------------------------------------------------- RUN
if __name__ == "__main__":
    rows = get_data()
    df = to_table(rows)
    save_to_sql(df)
    export_csv()                 # creates postings.csv for Power BI
    per_company = analyse()
    make_chart(per_company)
