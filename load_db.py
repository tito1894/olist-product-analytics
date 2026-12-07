import duckdb
from pathlib import Path

DATA = Path("data")
con = duckdb.connect("olist.duckdb")

for csv in sorted(DATA.glob("*.csv")):
    table = csv.stem.replace("olist_", "").replace("_dataset", "")
    con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv_auto('{csv.as_posix()}')")
    rows = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    print(f"{table:35} {rows:>8,} rows")

con.close()