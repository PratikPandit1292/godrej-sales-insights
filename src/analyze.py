"""
Analysis stage: runs every query in sql/business_queries.sql against DuckDB,
saves each result as a mart_<name> table (for the dashboard) and as a CSV (for the repo).
"""
import re
from pathlib import Path

import duckdb

DB = Path("data/processed/sales.duckdb")
SQL_FILE = Path("sql/business_queries.sql")
OUT_DIR = Path("reports/tables")


def load_queries(path: Path = SQL_FILE) -> dict:
    """Split the SQL file on '-- name: xyz' markers into {name: sql}."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.MULTILINE)
    return {parts[i]: parts[i + 1].strip().rstrip(";") for i in range(1, len(parts), 2)}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))

    for name, sql in load_queries().items():
        df = con.execute(sql).df()
        con.register("tmp_result", df)
        con.execute(f"CREATE OR REPLACE TABLE mart_{name} AS SELECT * FROM tmp_result")
        con.unregister("tmp_result")

        df.to_csv(OUT_DIR / f"{name}.csv", index=False)
        print(f"\n=== {name} ({len(df)} rows) ===")
        print(df.head(8).to_string(index=False))

    con.close()


if __name__ == "__main__":
    main()