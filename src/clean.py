"""
Cleaning + validation stage of the sales pipeline.
Raw CSV -> dedupe -> standardize -> quarantine bad rows -> schema validation -> DuckDB.
Bad rows are never silently dropped: they go to a rejected file with a reason.
"""
import json
from pathlib import Path

import duckdb
import pandas as pd

try:
    import pandera.pandas as pa
except ImportError:  # older pandera versions
    import pandera as pa

RAW = Path("data/raw/sales_raw.csv")
OUT_DB = Path("data/processed/sales.duckdb")
REJECTED = Path("data/processed/rejected_rows.csv")
REPORT = Path("data/processed/data_quality_report.json")

VALID_REGIONS = ["North", "South", "East", "West", "Central", "North-East", "Unknown"]
VALID_CHANNELS = ["General Trade", "Modern Trade", "E-commerce"]
VALID_CATEGORIES = ["Soap", "Hair Colour", "Home Insecticide", "Air Freshener", "Hand Wash"]

SCHEMA = pa.DataFrameSchema(
    {
        "date": pa.Column("datetime64[ns]"),
        "sku_id": pa.Column(str),
        "sku_name": pa.Column(str),
        "category": pa.Column(str, pa.Check.isin(VALID_CATEGORIES)),
        "region": pa.Column(str, pa.Check.isin(VALID_REGIONS)),
        "channel": pa.Column(str, pa.Check.isin(VALID_CHANNELS)),
        "units_sold": pa.Column(int, pa.Check.ge(0)),
        "discount_pct": pa.Column(int, pa.Check.in_range(0, 100)),
        "revenue": pa.Column(float, pa.Check.ge(0)),
    },
    coerce=True,
    strict=True,
)


def load_raw(path: Path = RAW) -> pd.DataFrame:
    return pd.read_csv(path)


def remove_duplicates(df: pd.DataFrame, report: dict) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    report["duplicates_removed"] = before - len(df)
    return df


def standardize(df: pd.DataFrame, report: dict) -> pd.DataFrame:
    df = df.copy()
    original = df["region"].copy()

    df["region"] = df["region"].str.strip().str.title()
    report["region_labels_standardized"] = int((original.notna() & (original != df["region"])).sum())

    report["region_missing_filled"] = int(df["region"].isna().sum())
    df["region"] = df["region"].fillna("Unknown")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


def quarantine_bad_rows(df: pd.DataFrame, report: dict):
    """Split into (clean, rejected). Each rejected row carries a reject_reason."""
    rejected = []

    def split(frame, mask, reason, key):
        bad = frame[mask].assign(reject_reason=reason)
        report[key] = len(bad)
        rejected.append(bad)
        return frame[~mask]

    df = split(df, df["date"].isna(), "invalid_date", "rejected_invalid_date")
    df = split(df, df["units_sold"] < 0, "negative_units", "rejected_negative_units")

    # Revenue typo check: price per unit should stay close to the SKU's typical price
    unit_price = df["revenue"] / df["units_sold"].where(df["units_sold"] > 0)
    typical_price = unit_price.groupby(df["sku_id"]).transform("median")
    df = split(df, unit_price > 3 * typical_price, "revenue_outlier", "rejected_revenue_outliers")

    return df.reset_index(drop=True), pd.concat(rejected, ignore_index=True)


def validate(df: pd.DataFrame) -> pd.DataFrame:
    """Raises a SchemaError if anything breaks the data contract."""
    return SCHEMA.validate(df)


def load_to_duckdb(df: pd.DataFrame, db_path: Path = OUT_DB) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.register("clean_df", df)
    con.execute("CREATE OR REPLACE TABLE sales_clean AS SELECT * FROM clean_df")
    con.close()


def main() -> None:
    report = {}
    df = load_raw()
    report["rows_raw"] = len(df)

    df = remove_duplicates(df, report)
    df = standardize(df, report)
    df, rejected = quarantine_bad_rows(df, report)
    df = validate(df)

    report["rows_clean"] = len(df)
    report["clean_pct"] = round(100 * len(df) / report["rows_raw"], 2)

    load_to_duckdb(df)
    REJECTED.parent.mkdir(parents=True, exist_ok=True)
    rejected.to_csv(REJECTED, index=False)
    REPORT.write_text(json.dumps(report, indent=2))

    print("Data quality report:")
    print(json.dumps(report, indent=2))
    print(f"\nClean table -> {OUT_DB} (sales_clean)")
    print(f"Rejected rows -> {REJECTED}")


if __name__ == "__main__":
    main()