"""Weekly business brief: SQL marts -> facts -> Groq LLM (template fallback).

The LLM only *narrates* numbers computed here; it never calculates them.
Output: reports/weekly_brief.md
"""
import json
import os
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "sales.duckdb"
REPORT = ROOT / "data" / "processed" / "data_quality_report.json"
OUT = ROOT / "reports" / "weekly_brief.md"

# Groq retires models regularly; override with the GROQ_MODEL environment variable.
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def _q(con, sql: str) -> pd.DataFrame:
    return con.execute(sql).df()


def collect_facts() -> dict:
    con = duckdb.connect(str(DB), read_only=True)
    try:
        mix = _q(con, "SELECT * FROM mart_channel_mix_quarterly "
                      "WHERE channel = 'E-commerce' ORDER BY quarter")
        sku = _q(con, "SELECT * FROM mart_sku_ranking ORDER BY revenue_rank")
        disc = _q(con, "SELECT * FROM mart_discount_effectiveness ORDER BY discount_pct")
        by_cat = _q(con, "SELECT category, SUM(revenue) AS revenue FROM sales_clean "
                         "GROUP BY 1 ORDER BY 2 DESC")
        by_region = _q(con, "SELECT region, SUM(revenue) AS revenue FROM sales_clean "
                            "WHERE region <> 'Unknown' GROUP BY 1 ORDER BY 2 DESC")
        total_rev = float(_q(con, "SELECT SUM(revenue) AS r FROM sales_clean")["r"].iloc[0])
        span = _q(con, "SELECT MIN(date) AS a, MAX(date) AS b FROM sales_clean")
    finally:
        con.close()

    first_q, last_q = mix.iloc[0], mix.iloc[-1]
    deepest = disc.iloc[-1]
    facts = {
        "period_covered": f"{pd.Timestamp(span['a'].iloc[0]):%b %Y} to {pd.Timestamp(span['b'].iloc[0]):%b %Y}",
        "total_revenue_over_whole_period_inr_crore": round(total_rev / 1e7, 2),
        "ecommerce_share_start_pct": round(float(first_q["share_pct"]), 1),
        "ecommerce_share_start_quarter": str(pd.Timestamp(first_q["quarter"]).to_period("Q")),
        "ecommerce_share_end_pct": round(float(last_q["share_pct"]), 1),
        "ecommerce_share_end_quarter": str(pd.Timestamp(last_q["quarter"]).to_period("Q")),
        "top_sku": str(sku.iloc[0]["sku_name"]),
        "top_sku_revenue_share_pct": round(float(sku.iloc[0]["revenue_share_pct"]), 1),
        "top4_sku_revenue_share_pct": round(float(sku["revenue_share_pct"].head(4).sum()), 1),
        "top_category": str(by_cat.iloc[0]["category"]),
        "top_region": str(by_region.iloc[0]["region"]),
        "deepest_discount_pct": int(deepest["discount_pct"]),
        "deepest_discount_unit_lift_pct": round(float(deepest["unit_lift_pct"]), 1),
        "deepest_discount_revenue_lift_pct": round(float(deepest["revenue_lift_pct"]), 1),
    }
    if REPORT.exists():
        rep = json.loads(REPORT.read_text())
        facts["rows_raw"] = int(rep["rows_raw"])
        facts["rows_clean"] = int(rep["rows_clean"])
        facts["clean_pct"] = float(rep["clean_pct"])
    return facts


def template_brief(f: dict) -> str:
    """No-API fallback so the pipeline never breaks."""
    return (
        f"**Headline:** E-commerce is the fastest-moving channel, rising from "
        f"{f['ecommerce_share_start_pct']}% of revenue ({f['ecommerce_share_start_quarter']}) to "
        f"{f['ecommerce_share_end_pct']}% ({f['ecommerce_share_end_quarter']}).\n\n"
        f"- **Concentration:** {f['top_sku']} is the top SKU at {f['top_sku_revenue_share_pct']}% of revenue; "
        f"the top 4 SKUs make up {f['top4_sku_revenue_share_pct']}%.\n"
        f"- **Where sales come from:** {f['top_category']} is the largest category and "
        f"{f['top_region']} the largest known region.\n"
        f"- **Discounts:** a {f['deepest_discount_pct']}% discount lifts units by "
        f"{f['deepest_discount_unit_lift_pct']}% but revenue by only {f['deepest_discount_revenue_lift_pct']}%.\n\n"
        f"**Recommendation:** protect e-commerce momentum, watch dependence on the top SKUs, "
        f"and avoid deep discounts unless margins can absorb them."
    )


def llm_brief(f: dict) -> str:
    from groq import Groq  # imported here so the template path works without the package

    client = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=45)
    system = (
        "You are a senior FMCG business analyst writing a short weekly brief for a sales head. "
        "Use ONLY the numbers in the JSON facts; never invent, round differently or calculate new figures. "
        "Format: one bold headline sentence, then exactly 3 bullet points, then one bold 'Recommendation:' line. "
        "Maximum 150 words. Plain, confident business English. "
        "Rules: (1) Totals cover the whole 'period_covered', never call them 'this quarter', 'this week' or 'this month'. "
        "(2) Do not claim causes, trends or links between facts that the JSON does not state "
        "(e.g. do not tie e-commerce growth to a region). "
        "(3) Every recommendation must follow directly from the facts; when discussing discounts, "
        "point out that the revenue lift is much smaller than the unit lift."
    )
    user = "Facts (simulated data):\n" + json.dumps(f, indent=2)
    extra = {"reasoning_effort": "low"} if MODEL.startswith("openai/gpt-oss") else {}
    last_problem = "unknown"
    for _attempt in range(2):
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.3,
            max_completion_tokens=4000,  # reasoning models spend tokens "thinking" first
            extra_body=extra,
        )
        choice = resp.choices[0]
        text = (choice.message.content or "").strip()
        if choice.finish_reason == "length":
            last_problem = "response cut off (token limit)"
        elif "recommendation" not in text.lower():
            last_problem = "response incomplete (no Recommendation line)"
        else:
            return text
    raise ValueError(last_problem)


def main() -> None:
    if not DB.exists():
        raise SystemExit("Database not found. Run clean.py and analyze.py first.")

    facts = collect_facts()
    source = "template (no GROQ_API_KEY set)"
    body = None

    if os.getenv("GROQ_API_KEY"):
        try:
            body = llm_brief(facts)
            source = f"Groq `{MODEL}`"
        except Exception as exc:  # network, auth, retired model, etc.
            print(f"[weekly_brief] LLM call failed ({type(exc).__name__}: {exc}). Using template.")
            source = "template (LLM call failed)"
    if body is None:
        body = template_brief(facts)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        f"# Weekly sales brief - {date.today():%d %b %Y}\n\n{body}\n\n"
        f"---\n*Generated by: {source}. All data is simulated.*\n",
        encoding="utf-8",
    )
    print(f"[weekly_brief] wrote {OUT.relative_to(ROOT)} using {source}")


if __name__ == "__main__":
    main()