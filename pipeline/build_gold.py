"""Build the gold layer: analysis-ready tables from data/silver/taps.parquet."""
import duckdb, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
SILVER = f"{ROOT}/data/silver/taps.parquet"
STATIONS = f"{ROOT}/data/raw/stations.csv"
NAMES = f"{ROOT}/data/reference/station_current_names.csv"
RAW = f"{ROOT}/data/raw"
GOLD = f"{ROOT}/data/gold"
os.makedirs(GOLD, exist_ok=True)
con = duckdb.connect()

# 1. Station dimension: one row per station, with location and opening date
con.sql(f"""
CREATE OR REPLACE TABLE dim_station AS
WITH official AS (
  SELECT trim(regexp_replace(regexp_replace(location_name_english, '\\s+', ' ', 'g'),
              '\\s*(\\(Green Line \\))?\\s*Metro Station$', '', 'i')) AS official_name,
         replace(replace(line_name, ' Metro line', ''), ' Metro Line', '') AS line,
         station_location_latitude  AS lat,
         station_location_longitude AS lon,
         CAST(station_opening_date AS DATE) AS opened,
         zone_id
  FROM read_csv('{STATIONS}')
),
used AS (
  SELECT station, official_name, string_agg(DISTINCT line, '+' ORDER BY line) AS lines
  FROM '{SILVER}' GROUP BY 1, 2
)
SELECT u.station, u.official_name, u.lines,
       lines LIKE '%+%' AS is_interchange,
       any_value(o.lat) AS lat, any_value(o.lon) AS lon,
       min(o.opened) AS opened, any_value(o.zone_id) AS zone_id
FROM used u LEFT JOIN official o ON lower(o.official_name) = lower(u.official_name)
GROUP BY 1, 2, 3
ORDER BY 1
""")

# 1b. Add today's station name (stations were renamed again in 2025-26)
con.sql(f"""
CREATE OR REPLACE TABLE dim_station AS
SELECT d.*, n.current_name
FROM dim_station d
LEFT JOIN (SELECT DISTINCT station, current_name FROM read_csv('{NAMES}')) n USING (station)
ORDER BY station
""")

# 1c. Official monthly riders per station (RTA/DDSE totals: use these for "how many")
con.sql(f"""
CREATE OR REPLACE TABLE fct_official_monthly AS
WITH o AS (
  SELECT Title, 'Red' AS line, CAST(Year AS INT) y, CAST(Month_Number AS INT) m, TRY_CAST(Value AS BIGINT) riders
  FROM read_csv('{RAW}/official_ridership_red_line.csv', all_varchar=true)
  UNION ALL
  SELECT Title, 'Green', CAST(Year AS INT), CAST(Month_Number AS INT), TRY_CAST(Value AS BIGINT)
  FROM read_csv('{RAW}/official_ridership_green_line.csv', all_varchar=true)
)
SELECT make_date(y, m, 1) AS month, n.station, n.current_name, o.line, SUM(o.riders) AS riders
FROM o JOIN read_csv('{NAMES}') n ON n.official_title = o.Title
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 4
""")

# 1d. Take each station's lines from the official data (the tap sample lists interchange stations under one line only)
con.sql("""
CREATE OR REPLACE TABLE dim_station AS
SELECT d.* REPLACE (COALESCE(o.lines, d.lines) AS lines, COALESCE(o.lines, d.lines) LIKE '%+%' AS is_interchange)
FROM dim_station d
LEFT JOIN (SELECT station, string_agg(DISTINCT line, '+' ORDER BY line) AS lines
           FROM fct_official_monthly GROUP BY 1) o USING (station)
ORDER BY station
""")

# 2. Daily entries and exits per station (uses every row)
con.sql(f"""
CREATE OR REPLACE TABLE fct_station_daily AS
SELECT txn_date AS date, station,
       COUNT(*) FILTER (WHERE direction = 'entry') AS entries,
       COUNT(*) FILTER (WHERE direction = 'exit')  AS exits,
       COUNT(*) AS taps
FROM '{SILVER}'
GROUP BY 1, 2
ORDER BY 1, 2
""")

# 3. Hourly entries and exits per station (only rows with a real time)
con.sql(f"""
CREATE OR REPLACE TABLE fct_station_hourly AS
SELECT txn_date AS date, hour, weekday, station,
       COUNT(*) FILTER (WHERE direction = 'entry') AS entries,
       COUNT(*) FILTER (WHERE direction = 'exit')  AS exits
FROM '{SILVER}'
WHERE NOT is_midnight_flag
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 4
""")

# 4. Network daily totals
con.sql("""
CREATE OR REPLACE TABLE fct_network_daily AS
SELECT date, SUM(entries) AS entries, SUM(exits) AS exits, SUM(taps) AS taps,
       COUNT(DISTINCT station) AS active_stations
FROM fct_station_daily GROUP BY 1 ORDER BY 1
""")

for t in ["dim_station", "fct_station_daily", "fct_station_hourly", "fct_network_daily", "fct_official_monthly"]:
    con.sql(f"COPY {t} TO '{GOLD}/{t}.parquet' (FORMAT parquet)")
    n = con.sql(f"SELECT COUNT(*) FROM {t}").fetchall()[0][0]
    print(f"{t:22s} {n:>9,} rows")

print("\nStations with no location match:")
print(con.sql("SELECT station, official_name FROM dim_station WHERE lat IS NULL").df())

print("\nOfficial riders per year (should match RTA reports):")
print(con.sql("SELECT year(month) yr, SUM(riders) riders FROM fct_official_monthly GROUP BY 1 ORDER BY 1").df().to_string(index=False))

print("\nTop 10 stations by entries:")
print(con.sql("""SELECT station, SUM(entries) entries FROM fct_station_daily
                 GROUP BY 1 ORDER BY 2 DESC LIMIT 10""").df())

print("\nAverage entries by hour (whole network):")
print(con.sql("""SELECT hour, ROUND(AVG(e),1) avg_entries FROM
                 (SELECT date, hour, SUM(entries) e FROM fct_station_hourly GROUP BY 1,2)
                 GROUP BY 1 ORDER BY 1""").df().to_string(index=False))
