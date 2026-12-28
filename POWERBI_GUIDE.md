# Power BI: Job Repost Analysis

Build the same repost analysis as an interactive Power BI report. The repost
logic lives in **DAX measures**, so everything stays dynamic and filterable.

## 1. Get the data in

1. Run the Python script first so it creates **`postings.csv`**:
   ```bash
   python main.py
   ```
2. Open **Power BI Desktop** → **Home → Get data → Text/CSV** → pick
   `postings.csv` → **Load**.
   - The table is named `postings` with columns:
     `id, company, title, city, created, signature, run_date`.
3. (Optional) In **Transform data**, set `created` and `run_date` to **Date**
   type, and `id` to **Text**.

> To refresh later: re-run `python main.py` (it overwrites `postings.csv` with the
> latest accumulated data), then **Home → Refresh** in Power BI.

## 2. Create the measures

Right-click the `postings` table → **New measure** → paste each one.

```DAX
Total Postings = COUNTROWS ( postings )
```
```DAX
Unique Jobs = DISTINCTCOUNT ( postings[signature] )
```
```DAX
Reposts = [Total Postings] - [Unique Jobs]
```
```DAX
Repost % = DIVIDE ( [Reposts], [Total Postings] )
```
Format **Repost %** as Percentage (Measure tools → % ).

For the company-level headline numbers:

```DAX
Total Companies = DISTINCTCOUNT ( postings[company] )
```
```DAX
Reposting Companies =
COUNTROWS (
    FILTER (
        VALUES ( postings[company] ),
        [Reposts] > 0
    )
)
```
```DAX
% Companies Reposting = DIVIDE ( [Reposting Companies], [Total Companies] )
```

Because `[Repost %]`, `[Reposts]` etc. are measures, they automatically
recalculate per company when you put `company` on a visual, so there is no per-company
formula needed.

## 3. Build the visuals

**A. KPI cards** (top of the page)
- Card → `Repost %`  → "What share of postings are repeats"
- Card → `% Companies Reposting`
- Card → `Total Postings`

**B. Top reposting companies** (the main chart)
- **Clustered bar chart**
- Y-axis: `company`
- X-axis: `Repost %`
- **Visual-level filter:** add `Total Postings` → *is greater than or equal to* **3**
  (so a company with one posting can't show a misleading 0% or 100%).
- Sort descending by `Repost %`.

**C. Company detail table**
- **Table** with: `company`, `Total Postings`, `Unique Jobs`, `Reposts`, `Repost %`
- Sort by `Reposts` descending.

**D. Most-reposted individual jobs**
- **Table** (or Matrix) with: `company`, `title`, `city`, and `Total Postings`
  (rename the value to "Times Posted").
- Sort by `Total Postings` descending. Each row is one job signature.

**E. (Optional) Reposting over time**
- **Line chart**: Axis `created`, Value `Total Postings`. Run the script on a few
  different days and this shows how reposting builds up.

## 4. Polish

- Add a **slicer** on `city` and one on `company` so you can drill in.
- Title the page "Who reposts the same job the most?"
- Conditional formatting on the `Repost %` column (red = high) in the detail table.

That's the full report: the KPI cards answer "what's the overall repost rate,"
the bar chart ranks the worst offenders, and the tables let you drill into exactly
which jobs get reposted again and again.
