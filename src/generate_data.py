"""
Generates realistic SYNTHETIC FMCG sales data (Godrej-style categories).
All numbers are simulated - no real company data is used.
Dirty records are injected on purpose so the cleaning step has real work.
"""
import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)  # fixed seed = same data every run

# ---------- Master data ----------
SKUS = pd.DataFrame(
    [
        ("SKU001", "Bath Soap Citrus 100g",   "Soap",             35, 14),
        ("SKU002", "Bath Soap Herbal 100g",   "Soap",             38, 11),
        ("SKU003", "Hair Colour Black 50ml",  "Hair Colour",      75, 6),
        ("SKU004", "Hair Colour Brown 50ml",  "Hair Colour",      80, 4),
        ("SKU005", "Mosquito Coil 10pk",      "Home Insecticide", 45, 12),
        ("SKU006", "Mosquito Liquid Refill",  "Home Insecticide", 85, 9),
        ("SKU007", "Room Freshener 250ml",    "Air Freshener",    120, 5),
        ("SKU008", "Liquid Handwash 200ml",   "Hand Wash",        99, 7),
    ],
    columns=["sku_id", "sku_name", "category", "base_price", "base_demand"],
)

REGION_WEIGHT = {"North": 1.1, "South": 1.2, "East": 0.8,
                 "West": 1.3, "Central": 0.7, "North-East": 0.4}
CHANNEL_WEIGHT = {"General Trade": 1.0, "Modern Trade": 0.6, "E-commerce": 0.35}

# Month-by-month demand multiplier per category (Jan..Dec)
SEASONALITY = {
    "Soap":             [0.9, 0.9, 1.0, 1.2, 1.3, 1.1, 0.9, 0.9, 0.9, 1.0, 1.0, 0.9],
    "Hair Colour":      [0.9, 0.9, 0.9, 1.0, 1.0, 0.9, 0.9, 1.0, 1.1, 1.4, 1.4, 1.1],
    "Home Insecticide": [0.6, 0.6, 0.8, 1.0, 1.2, 1.6, 1.8, 1.7, 1.4, 1.0, 0.7, 0.6],
    "Air Freshener":    [0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9, 1.0, 1.1, 1.4, 1.5, 1.2],
    "Hand Wash":        [1.0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.1, 1.1, 1.0, 1.0, 1.0, 1.0],
}

# ---------- Build the full grid: every date x sku x region x channel ----------
dates = pd.date_range("2024-01-01", "2025-12-31", freq="D")
df = pd.MultiIndex.from_product(
    [dates, SKUS["sku_id"], list(REGION_WEIGHT), list(CHANNEL_WEIGHT)],
    names=["date", "sku_id", "region", "channel"],
).to_frame(index=False)

df = df.merge(SKUS, on="sku_id")

# ---------- Demand model ----------
t = (df["date"] - df["date"].min()).dt.days / (len(dates) - 1)  # 0 -> 1 over time
month_idx = df["date"].dt.month - 1
season = np.array([SEASONALITY[c][m] for c, m in zip(df["category"], month_idx)])

# E-commerce grows fast over time; other channels barely move
trend = np.where(df["channel"] == "E-commerce", 1 + 1.2 * t, 1 + 0.05 * t)

# Random promo discounts; deeper discount lifts units
df["discount_pct"] = rng.choice([0, 0, 0, 0, 5, 10, 15, 20], size=len(df))
discount_lift = 1 + 0.02 * df["discount_pct"]

lam = (
    df["base_demand"]
    * df["region"].map(REGION_WEIGHT)
    * df["channel"].map(CHANNEL_WEIGHT)
    * season * trend * discount_lift
)
df["units_sold"] = rng.poisson(lam)
df["revenue"] = (df["units_sold"] * df["base_price"]
                 * (1 - df["discount_pct"] / 100)).round(2)

df = df[["date", "sku_id", "sku_name", "category", "region", "channel",
         "units_sold", "discount_pct", "revenue"]]

# ---------- Inject realistic dirt (the cleaning step will fix these) ----------
n = len(df)
df["date"] = df["date"].dt.strftime("%Y-%m-%d")

# 1. Missing regions (~1%)
df.loc[rng.choice(n, int(n * 0.01), replace=False), "region"] = np.nan
# 2. Inconsistent text (~2%)
idx = rng.choice(n, int(n * 0.02), replace=False)
df.loc[idx, "region"] = df.loc[idx, "region"].astype("string").str.upper() + " "
# 3. Negative units, e.g. bad returns entries (~0.2%)
df.loc[rng.choice(n, int(n * 0.002), replace=False), "units_sold"] *= -1
# 4. Revenue outliers from typos (~0.1%)
df.loc[rng.choice(n, int(n * 0.001), replace=False), "revenue"] *= 100
# 5. Exact duplicate rows (~0.5%)
df = pd.concat([df, df.sample(int(n * 0.005), random_state=1)], ignore_index=True)

# ---------- Save ----------
out = Path("data/raw/sales_raw.csv")
out.parent.mkdir(parents=True, exist_ok=True)
df.sample(frac=1, random_state=7).to_csv(out, index=False)  # shuffle rows

print(f"Saved {len(df):,} rows to {out}")
print(f"Date range: {dates.min().date()} -> {dates.max().date()}")