# FMCG Sales Insights

An automated analytics pipeline for a simulated FMCG business: **synthetic sales data → cleaning & validation → SQL marts → interactive dashboard → weekly AI-written brief**, with tests and CI on every push.

[![pipeline](https://github.com/PratikPandit1292/godrej-sales-insights/actions/workflows/pipeline.yml/badge.svg)](https://github.com/PratikPandit1292/godrej-sales-insights/actions/workflows/pipeline.yml)

**Live demo:** https://godrej-sales-insights-nel2hhehbp6p2fffjpwhkw.streamlit.app/  
> All data is simulated. No real company data is used.

Hosted on a free tier. If the app is asleep, click "Yes, get this app back up!" and wait about a minute.



<table>
  <tr>
    <td><img src="docs/Screenshots/Overview.png" alt="Overview-1"></td>
    <td><img src="docs/Screenshots/Overview-2.png" alt="Overview-2"></td>
    <td><img src="docs/Screenshots/Channels.png" alt="Channels and regions"></td>
    <td><img src="docs/Screenshots/Discount.png" alt="Discounts and seasonality"></td>
    <td><img src="docs/Screenshots/Data-Quality.png" alt="Data-Quality"></td>
 
  </tr>
</table>

---

## The business questions

1. Is the sales mix shifting between **General Trade, Modern Trade and E-commerce**?
2. How **concentrated** is revenue in a few SKUs?
3. Do **discounts actually pay off**, or do they only move volume?
4. Which categories and regions are **growing**, and how seasonal is demand?
5. Can the numbers be **trusted**? (data quality is reported, not hidden)

## Key findings

| Question | Finding |
|---|---|
| Channel shift | E-commerce share of revenue grew from **19.1%** (2024Q1) to **30.6%** (2025Q4) |
| SKU concentration | Mosquito Liquid Refill leads with **18.5%** of revenue; the top 4 of 8 SKUs make up **61.6%** |
| Discounts | A 20% discount lifts units by **40.8%** but revenue by only **13.1%** |
| Growth | All five categories grew 11-12% year on year; West was the fastest-growing region (12.3%) |
| Data quality | **99.22%** of raw rows passed validation (104,960 of 105,790) |

## Architecture

```mermaid
flowchart LR
    A[generate_data.py<br/>synthetic raw CSV] --> B[clean.py<br/>validate + quarantine]
    B --> C[(DuckDB<br/>sales_clean)]
    C --> D[analyze.py<br/>SQL marts + CSV reports]
    D --> E[Streamlit dashboard]
    D --> F[weekly_brief.py<br/>Groq LLM + template fallback]
    B --> G[rejected_rows.csv<br/>data_quality_report.json]
    G --> E
```

## Data quality: what the cleaning step does

Raw rows: **105,790**. Nothing is silently dropped; every decision is counted and reported.

| Check | Rows affected | Treatment |
|---|---|---|
| Duplicates | 526 | Removed |
| Region label variants | 2,074 | Standardised |
| Missing region | 1,052 | Kept, labelled `Unknown` |
| Negative units | 202 | Quarantined to `rejected_rows.csv` |
| Revenue outliers | 102 | Quarantined to `rejected_rows.csv` |
| Invalid dates | 0 | Quarantined if found |

The dashboard's **Data Quality** tab shows these numbers live.

## Dashboard

- **Overview:** headline KPIs, monthly revenue trend, revenue by category
- **Channels & Regions:** channel mix by quarter (% of revenue), revenue by region
- **Discounts & Seasonality:** unit, revenue and estimated profit effect of discounts (adjustable margin what-if), plus a seasonality heatmap per category
- **Data Quality:** validation summary and a sample of quarantined rows
- Sidebar filters for category, region, channel and date range
- Styling lives in a separate `app/theme.py` module, so the UI can change without touching analysis logic

## Weekly brief (LLM, with guardrails)

`src/weekly_brief.py` turns the SQL marts into a short business brief using the Groq API.

- The LLM **only narrates** numbers computed in SQL and Python; it never calculates them
- The prompt forbids invented causes and unsupported recommendations
- The output is checked for completeness; if the call fails, is cut off or no key is set, a **template brief** is written instead, so the pipeline never breaks

Output: `reports/weekly_brief.md`

## Run it locally

```powershell
git clone https://github.com/PratikPandit1292/godrej-sales-insights.git
cd godrej-sales-insights
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

python run_pipeline.py          # generate -> clean -> analyze -> brief
streamlit run app\dashboard.py  # open the dashboard
python -m pytest -q             # run the tests
```

Optional: set `GROQ_API_KEY` in your terminal for the AI-written brief. Without it, the template brief is used.

```powershell
$env:GROQ_API_KEY = "your-key"
```

## Automation (GitHub Actions)

`.github/workflows/pipeline.yml` runs on every push and pull request, and every Monday morning:
install → run full pipeline → run tests → publish the brief and quality report as downloadable artifacts. The Groq key is stored as an encrypted repository secret.

## Project structure

```
app/            dashboard.py, theme.py
src/            generate_data.py, clean.py, analyze.py, weekly_brief.py
sql/            business_queries.sql
tests/          test_clean.py, test_sql.py
data/           raw/ and processed/ (DuckDB file is rebuilt, not committed)
reports/tables/ CSV exports of each SQL mart
run_pipeline.py one-command pipeline runner
```

## Design decisions

- **Quarantine, don't delete:** bad rows go to a separate file with a reason, so data loss is auditable
- **SQL marts as the single source of truth:** the dashboard and the weekly brief read the same tables, so their numbers can't disagree
- **Read-only database connections** in the dashboard, so it can't modify data
- **Self-building on first run:** if the DuckDB file is missing (for example on a fresh deployment), the dashboard builds it from the raw CSV
- **Honest what-if analysis:** the discount profit estimate is labelled illustrative and exposes its margin assumption

## Tech stack

Python · pandas · DuckDB (SQL) · Plotly · Streamlit · pytest · GitHub Actions · Groq API

## Author

Pratik Pandit - [GitHub](https://github.com/PratikPandit1292)
