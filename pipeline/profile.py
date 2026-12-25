import duckdb
import pandas as pd

pd.set_option("display.width", 200, "display.max_columns", 20)
con = duckdb.connect()
f = "'data/raw/ridership_trips_0001.csv'"

print(con.sql(f"SELECT * FROM {f} LIMIT 5").df(), "\n")

print("== Size and date range ==")
print(con.sql(f"""
  SELECT COUNT(*) AS rows, MIN(txn_date) AS first_date, MAX(txn_date) AS last_date,
         COUNT(DISTINCT txn_date) AS days
  FROM {f}""").df(), "\n")

print("== Transaction types ==")
print(con.sql(f"SELECT txn_type, COUNT(*) n FROM {f} GROUP BY 1 ORDER BY 2 DESC").df(), "\n")

print("== Lines ==")
print(con.sql(f"SELECT line_name, COUNT(*) n FROM {f} GROUP BY 1 ORDER BY 2 DESC").df(), "\n")

print("== Missing values per column ==")
cols = ["txn_type","txn_date","txn_time","start_location","end_location","start_zone","end_zone","line_name"]
print(con.sql(f"SELECT " + ", ".join([f"SUM(CASE WHEN {c} IS NULL THEN 1 ELSE 0 END) AS {c}" for c in cols]) + f" FROM {f}").df(), "\n")

print("== Distinct stations ==")
print(con.sql(f"SELECT COUNT(DISTINCT start_location) start_st, COUNT(DISTINCT end_location) end_st FROM {f}").df(), "\n")

print("== Top 10 start stations ==")
print(con.sql(f"SELECT start_location, COUNT(*) n FROM {f} GROUP BY 1 ORDER BY 2 DESC LIMIT 10").df(), "\n")

print("== Time format sample ==")
print(con.sql(f"SELECT DISTINCT txn_time FROM {f} LIMIT 5").df())