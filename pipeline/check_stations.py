import duckdb
import pandas as pd

pd.set_option("display.width", 200, "display.max_rows", 200)
con = duckdb.connect()
t = "'data/silver/taps.parquet'"

print("== 1. Station activity date ranges (renames show up here) ==")
print(con.sql(f"""
  SELECT station, MIN(txn_date) first_seen, MAX(txn_date) last_seen, COUNT(*) n
  FROM {t} GROUP BY 1 ORDER BY first_seen, station
""").df().to_string())

print("\n== 2. Official station list (stations.csv) ==")
print(pd.read_csv("data/raw/stations.csv").to_string())

print("\n== 3. Share of taps with no real time, by year ==")
print(con.sql(f"""
  SELECT year, ROUND(100*AVG(is_midnight_flag::INT),1) pct_no_time, COUNT(*) n
  FROM {t} GROUP BY 1 ORDER BY 1
""").df())