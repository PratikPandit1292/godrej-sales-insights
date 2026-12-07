import pandas as pd
from src.clean import standardize, quarantine_bad_rows


def _base():
    return pd.DataFrame({
        "date": ["2024-01-01"] * 4,
        "sku_id": ["S1"] * 4,
        "sku_name": ["x"] * 4,
        "category": ["Soap"] * 4,
        "region": ["south ", "NORTH-EAST", None, "West"],
        "channel": ["General Trade"] * 4,
        "units_sold": [10, 10, 10, -5],
        "discount_pct": [0] * 4,
        "revenue": [100.0, 100.0, 100.0, 50.0],
    })


def test_standardize_fixes_region_labels():
    df = standardize(_base(), {})
    assert df["region"].tolist() == ["South", "North-East", "Unknown", "West"]


def test_negative_units_are_quarantined():
    df = standardize(_base(), {})
    clean, rejected = quarantine_bad_rows(df, {})
    assert len(clean) == 3
    assert rejected["reject_reason"].tolist() == ["negative_units"]


def test_revenue_outlier_is_quarantined():
    df = standardize(_base().iloc[:3].copy(), {})
    extra = df.iloc[[0]].copy()
    extra["revenue"] = 10000.0
    df = pd.concat([df, extra, df, df], ignore_index=True)
    clean, rejected = quarantine_bad_rows(df, {})
    assert "revenue_outlier" in rejected["reject_reason"].tolist()