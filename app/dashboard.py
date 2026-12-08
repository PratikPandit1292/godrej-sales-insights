"""Streamlit dashboard for the FMCG Sales Insights pipeline."""
import calendar
import html
import inspect
import json
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

from theme import PALETTE, HEAT_SCALE, LINE_FILL, inject_theme, hero, insight_cards, style_fig

DB = Path("data/processed/sales.duckdb")
REPORT = Path("data/processed/data_quality_report.json")
REJECTED = Path("data/processed/rejected_rows.csv")

st.set_page_config(page_title="FMCG Sales Insights", page_icon="📊", layout="wide")

inject_theme()

ROOT = Path(__file__).resolve().parents[1]


def ensure_database():
    """Fresh machine (e.g. Streamlit Cloud): build the DuckDB file from the raw CSV."""
    if DB.exists():
        return
    steps = []
    if not (ROOT / "data" / "raw" / "sales_raw.csv").exists():
        steps.append("src/generate_data.py")
    steps += ["src/clean.py", "src/analyze.py"]
    with st.spinner("First run: building the database from raw data (about 10 seconds)..."):
        for script in steps:
            result = subprocess.run([sys.executable, script], cwd=ROOT,
                                    capture_output=True, text=True)
            if result.returncode != 0:
                st.error(f"Pipeline step failed: {script}")
                st.code(result.stderr[-2000:])
                st.stop()


ensure_database()


# Newer Streamlit versions use width="stretch"; older ones use use_container_width.
_HAS_WIDTH_PARAM = "width" in inspect.signature(st.plotly_chart).parameters


def show(fig, hover=None):
    """Apply the theme to a Plotly figure and render it full-width."""
    fig = style_fig(fig)
    if hover:
        fig.update_layout(hovermode=hover)
    if _HAS_WIDTH_PARAM:
        st.plotly_chart(fig, width="stretch", theme=None)
    else:
        st.plotly_chart(fig, use_container_width=True, theme=None)


@st.cache_data
def load_table(sql: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def fmt_inr(x: float) -> str:
    """Indian-style money formatting: lakhs and crores."""
    if x >= 1e7:
        return f"₹{x / 1e7:.2f} Cr"
    if x >= 1e5:
        return f"₹{x / 1e5:.2f} L"
    return f"₹{x:,.0f}"


sales = load_table("SELECT * FROM sales_clean")
sales["date"] = pd.to_datetime(sales["date"])

# ---------------- Header + headline insights (from SQL marts) ----------------
hero("📊 FMCG Sales Insights",
     "Automated pipeline: synthetic FMCG sales → cleaning & validation → SQL marts → dashboard. All data is simulated.")

mix = load_table("SELECT * FROM mart_channel_mix_quarterly WHERE channel = 'E-commerce' ORDER BY quarter")
sku = load_table("SELECT * FROM mart_sku_ranking ORDER BY revenue_rank")
disc = load_table("SELECT * FROM mart_discount_effectiveness ORDER BY discount_pct")

first_q, last_q = mix.iloc[0], mix.iloc[-1]
top_sku = sku.iloc[0]
deepest = disc.iloc[-1]

first_label = pd.Timestamp(first_q["quarter"]).to_period("Q")
last_label = pd.Timestamp(last_q["quarter"]).to_period("Q")
top4_share = sku["revenue_share_pct"].head(4).sum()

insight_cards([
    ("🛒", "Channel shift",
     f"{first_q['share_pct']:.1f}% → {last_q['share_pct']:.1f}%",
     f"E-commerce share of revenue grew from {first_label} to {last_label}."),
    ("🏆", "Top SKU",
     f"{top_sku['revenue_share_pct']:.1f}%",
     f"{html.escape(str(top_sku['sku_name']))} leads revenue; the top 4 SKUs account for {top4_share:.1f}%."),
    ("🏷️", "Discounts",
     f"+{deepest['unit_lift_pct']:.1f}% units",
     f"A {int(deepest['discount_pct'])}% discount lifts units by {deepest['unit_lift_pct']:.1f}% "
     f"but revenue by only {deepest['revenue_lift_pct']:.1f}%."),
])

# ---------------- Sidebar filters ----------------
st.sidebar.header("Filters")
all_cats = sorted(sales["category"].unique())
all_regions = sorted(sales["region"].unique())
all_channels = sorted(sales["channel"].unique())

cats = st.sidebar.multiselect("Category", all_cats, default=all_cats)
regions = st.sidebar.multiselect("Region", all_regions, default=all_regions)
channels = st.sidebar.multiselect("Channel", all_channels, default=all_channels)

min_d, max_d = sales["date"].min().date(), sales["date"].max().date()
date_range = st.sidebar.date_input("Date range", (min_d, max_d), min_value=min_d, max_value=max_d)
if len(date_range) != 2:
    st.info("Select both a start date and an end date.")
    st.stop()
start, end = date_range

mask = (
    sales["category"].isin(cats)
    & sales["region"].isin(regions)
    & sales["channel"].isin(channels)
    & sales["date"].between(pd.Timestamp(start), pd.Timestamp(end))
)
df = sales[mask]
if df.empty:
    st.warning("No data for these filters.")
    st.stop()

# ---------------- Tabs ----------------
tab1, tab2, tab3, tab4 = st.tabs(
    ["Overview", "Channels & Regions", "Discounts & Seasonality", "Data Quality"]
)

with tab1:
    total_rev = df["revenue"].sum()
    ecom_share = 100 * df.loc[df["channel"] == "E-commerce", "revenue"].sum() / total_rev
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Revenue", fmt_inr(total_rev))
    c2.metric("Units sold", f"{df['units_sold'].sum():,}")
    c3.metric("Avg discount", f"{df['discount_pct'].mean():.1f}%")
    c4.metric("E-commerce share", f"{ecom_share:.1f}%")

    monthly = (
        df.assign(month=df["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month", as_index=False)["revenue"].sum()
    )
    fig = px.line(monthly, x="month", y="revenue", markers=True, title="Monthly revenue (₹)",
                  color_discrete_sequence=PALETTE)
    fig.update_traces(line=dict(width=3, shape="spline"),
                      fill="tozeroy", fillcolor=LINE_FILL)
    show(fig)

    by_cat = df.groupby("category", as_index=False)["revenue"].sum().sort_values("revenue")
    fig = px.bar(by_cat, x="revenue", y="category", orientation="h",
                 title="Revenue by category (₹)", color_discrete_sequence=PALETTE)
    show(fig, hover="y unified")

with tab2:
    quarterly = (
        df.assign(quarter=df["date"].dt.to_period("Q").astype(str))
        .groupby(["quarter", "channel"], as_index=False)["revenue"].sum()
    )
    fig = px.bar(quarterly, x="quarter", y="revenue", color="channel",
                 title="Channel mix by quarter (% of revenue)",
                 color_discrete_sequence=PALETTE)
    fig.update_layout(barmode="relative", barnorm="percent")
    show(fig)

    by_region = df.groupby("region", as_index=False)["revenue"].sum().sort_values("revenue", ascending=False)
    fig = px.bar(by_region, x="region", y="revenue", title="Revenue by region (₹)",
                 color_discrete_sequence=PALETTE)
    show(fig)
    st.caption("'Unknown' = rows whose region was missing in the raw data (kept, not dropped).")

with tab3:
    st.markdown("These two views are portfolio-wide (they ignore the sidebar filters).")

    st.subheader("Do discounts pay off?")
    margin = st.slider("Assumed gross margin (%) - illustrative only", 20, 80, 40) / 100
    d = disc.copy()
    d["Units lift %"] = d["unit_lift_pct"]
    d["Revenue lift %"] = d["revenue_lift_pct"]
    d["Est. profit change %"] = (
        (1 + d["unit_lift_pct"] / 100) * (margin - d["discount_pct"] / 100) / margin - 1
    ) * 100
    long = d.melt(id_vars="discount_pct",
                  value_vars=["Units lift %", "Revenue lift %", "Est. profit change %"],
                  var_name="metric", value_name="change_pct")
    fig = px.bar(long, x="discount_pct", y="change_pct", color="metric", barmode="group",
                 labels={"discount_pct": "Discount (%)", "change_pct": "Change vs no discount (%)"},
                 color_discrete_sequence=PALETTE)
    show(fig)
    st.caption("Profit change is a what-if: (1 + unit lift) × (margin − discount) ÷ margin − 1.")

    st.subheader("Seasonality by category")
    season = load_table("SELECT * FROM mart_category_seasonality")
    pivot = season.pivot(index="category", columns="month_num", values="seasonality_index")
    pivot.columns = [calendar.month_abbr[m] for m in pivot.columns]
    fig = px.imshow(pivot, text_auto=True, aspect="auto",
                    color_continuous_scale=HEAT_SCALE,
                    labels={"color": "Index (100 = category average)"})
    show(fig, hover="closest")

with tab4:
    if REPORT.exists():
        rep = json.loads(REPORT.read_text())
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Raw rows", f"{rep['rows_raw']:,}")
        c2.metric("Clean rows", f"{rep['rows_clean']:,}")
        c3.metric("Clean %", f"{rep['clean_pct']}%")
        c4.metric("Duplicates removed", f"{rep['duplicates_removed']:,}")
    if REJECTED.exists():
        rej = pd.read_csv(REJECTED)
        counts = rej["reject_reason"].value_counts().reset_index()
        counts.columns = ["reason", "rows"]
        fig = px.bar(counts, x="reason", y="rows", title="Quarantined rows by reason",
                     color_discrete_sequence=PALETTE)
        show(fig)
        st.subheader("Sample of quarantined rows")
        st.dataframe(rej.head(50))
    if not REPORT.exists() and not REJECTED.exists():
        st.info("No data-quality artifacts found. Run `python src\\clean.py` first.")