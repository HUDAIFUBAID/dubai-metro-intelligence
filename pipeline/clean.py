import duckdb, os

os.makedirs("data/silver", exist_ok=True)
con = duckdb.connect()

# 1. Read the raw taps and add useful columns
con.sql(r"""
CREATE OR REPLACE TABLE taps AS
WITH base AS (
  SELECT
    txn_type,
    CAST(txn_date AS DATE)                  AS txn_date,
    CAST(txn_time AS TIME)                  AS txn_time,
    COALESCE(end_location, start_location)  AS station_raw,
    COALESCE(end_zone, start_zone)          AS zone,
    line_name
  FROM 'data/raw/ridership_trips_*.csv'
)
SELECT
  CASE WHEN txn_type ILIKE 'check in%' THEN 'entry' ELSE 'exit' END AS direction,
  txn_date,
  txn_time,
  txn_date + txn_time                       AS txn_ts,
  EXTRACT(hour FROM txn_time)               AS hour,
  dayname(txn_date)                         AS weekday,
  EXTRACT(year FROM txn_date)               AS year,
  EXTRACT(month FROM txn_date)              AS month,
  trim(regexp_replace(regexp_replace(station_raw, '\s+', ' ', 'g'),
       '\s*Metro Station$', '', 'i'))       AS station,
  zone,
  replace(line_name, ' Metro Line', '')     AS line,
  (txn_time = TIME '00:00:00')              AS is_midnight_flag
FROM base
WHERE station_raw IS NOT NULL
""")

# 2. Fix renamed stations: old name + line -> one current station name
con.sql("""
CREATE OR REPLACE TABLE taps_final AS
SELECT t.* EXCLUDE (station),
       a.station,
       a.official_name,
       a.confidence AS alias_confidence
FROM taps t
JOIN read_csv('data/reference/station_aliases.csv') a
  ON t.station = a.raw_name AND t.line = a.line
""")

# 3. Save the clean table
con.sql("COPY taps_final TO 'data/silver/taps.parquet' (FORMAT parquet)")

# 4. Quick checks
print(con.sql("SELECT COUNT(*) AS rows, COUNT(DISTINCT station) AS stations FROM taps_final").df())
print(con.sql("SELECT station, COUNT(*) AS n FROM taps_final GROUP BY 1 ORDER BY 1").df().to_string())
