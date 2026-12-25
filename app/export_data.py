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
