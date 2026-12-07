import duckdb
import pandas as pd

from src.analyze import load_queries


def test_all_queries_execute_on_sample_data():
    df = pd.DataFrame({
        "date": pd.to_datetime(["2024-03-01", "2024-09-01", "2025-03-01", "2025-09-01"]),
        "sku_id": ["S1", "S1", "S2", "S2"],
        "sku_name": ["A", "A", "B", "B"],
        "category": ["Soap"] * 4,
        "region": ["South", "North", "South", "North"],
        "channel": ["E-commerce", "General Trade"] * 2,
        "units_sold": [10, 12, 15, 9],
        "discount_pct": [0, 10, 0, 10],
        "revenue": [100.0, 108.0, 150.0, 81.0],
    })
    con = duckdb.connect()
    con.register("sales_clean", df)

    queries = load_queries()
    assert len(queries) == 8
    for name, sql in queries.items():
        con.execute(sql)  # must not raise