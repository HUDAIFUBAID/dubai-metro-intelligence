"""Copy the small gold tables the app needs into app/data, so the app can run online
(the full data folders are not in git). Run after pipeline/build_gold.py and the forecasting notebook.

  python app/export_data.py
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC, DST = ROOT / "data" / "gold", ROOT / "app" / "data"
TABLES = ["dim_station", "fct_official_monthly", "fct_station_hourly", "fct_station_daily",
          "fct_network_daily", "forecast_station_monthly"]

DST.mkdir(parents=True, exist_ok=True)
for t in TABLES:
    src = SRC / f"{t}.parquet"
    if not src.exists():
        raise SystemExit(f"Missing {src}. Run pipeline/build_gold.py and notebooks/03_forecasting.ipynb first.")
    shutil.copy2(src, DST / src.name)
    print(f"copied {src.name:35s} {src.stat().st_size/1024:7.0f} KB")

# route order for drawing the lines on the map (official station ids run in order along each line)
import duckdb
raw = ROOT / "data" / "raw" / "stations.csv"
duckdb.sql(f"""
COPY (
  SELECT d.station, replace(replace(s.line_name, ' Metro line', ''), ' Metro Line', '') AS line,
         CAST(s.location_id AS INT) AS location_id
  FROM read_csv('{raw.as_posix()}') s
  JOIN read_parquet('{(SRC / "dim_station.parquet").as_posix()}') d
    ON lower(trim(regexp_replace(regexp_replace(s.location_name_english, '\\s+', ' ', 'g'),
             '\\s*(\\(Green Line \\))?\\s*Metro Station$', '', 'i'))) = lower(d.official_name)
) TO '{(DST / "station_routes.parquet").as_posix()}' (FORMAT parquet)""")
print("wrote station_routes.parquet")
