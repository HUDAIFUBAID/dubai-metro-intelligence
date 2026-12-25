# Dubai Metro Demand Intelligence

An end-to-end data project on Dubai Metro ridership: a data pipeline from raw RTA card taps to analysis tables, validation against official totals, exploratory analysis, and (in progress) forecasting, causal analysis, service optimization and an AI analyst built on Gemini.

**Status:** Phase 1 (data engineering) and Phase 2 (exploratory analysis) done. Phase 3 (forecasting) in progress.

## Key findings so far

1. **Ridership grew 31% from 2022 to 2025** (225M to 295M riders a year) and passed the pre-COVID peak of 204M (2018).
2. **10 of 53 stations take 40% of all entries**, most of them in Deira and Bur Dubai. BurJuman (5.8%) and Union (4.9%), the two interchange stations, lead.
3. **The network peaks at 6pm**, and weekday peaks are about 18% higher than weekend peaks.
4. **Morning taps separate home stations from work stations:** The Gardens, Al Rigga and Salah Al Din send riders out at 6–9am; Creek, Dubai Healthcare City and Al Fardan Exchange receive them.
5. **Demand is seasonal:** winter months run up to 18% above average and summer up to 18% below, with May the lowest.

## How the data was handled

- **Station renames resolved from the data.** Many stations were renamed over 10 years (for example Rashidiya → Centrepoint, Al Fahidi → Sharaf DG). Renames were found where one name's last day of activity is the day before another's first, then checked by line and fare zone. 70 raw name–line pairs map to 53 physical stations; the newest 2025–26 names were matched to the official data by monthly ridership patterns.
- **Validated against official totals.** Station shares in the trip-level sample match official DDSE station totals with a rank correlation of 0.999, and the official yearly totals match RTA's published reports (for example 294.7M riders in 2025).
- **Sample vs totals.** The trip-level file is a sample of taps, so it is used for patterns and shares; the official files are used for volumes.

## Pipeline

```
data/raw/        9 open datasets from Data Dubai (not in the repo; see data/SOURCES.md)
   │  pipeline/profile.py        profile the raw taps
   │  pipeline/clean.py          clean, resolve station renames
   ▼
data/silver/     taps.parquet: one row per tap, 53 stations
   │  pipeline/build_gold.py
   ▼
data/gold/       analysis tables
                 dim_station, fct_station_daily, fct_station_hourly,
                 fct_network_daily, fct_official_monthly
   │
   ▼
notebooks/02_eda.ipynb   exploratory analysis and findings
```

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install pandas pyarrow duckdb jupyter ipykernel matplotlib seaborn plotly nbformat

# download the raw files listed in data/SOURCES.md into data/raw/, then:
python pipeline/clean.py
python pipeline/build_gold.py
```

Then open `notebooks/02_eda.ipynb` and run all cells.

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Data engineering: ingestion, cleaning, station renames, gold tables, validation | ✅ |
| 2 | Exploratory analysis | ✅ |
| 3 | Forecasting: daily riders per station with uncertainty ranges (weather, holidays, Ramadan, events) | ⏳ |
| 4 | Causal analysis of events, anomaly detection | ⏳ |
| 5 | Train frequency optimization, Blue Line scenario | ⏳ |
| 6 | AI analyst: Gemini agents, text-to-SQL, evals | ⏳ |
| 7 | App and deployment | ⏳ |

## Tech stack

Python, SQL, DuckDB, pandas, Parquet, matplotlib, seaborn, plotly. Planned: LightGBM, Prophet, DoWhy, OR-Tools, LangGraph, Gemini API, FastAPI, Streamlit, Docker. Zero-cost: open data, open-source tools and free tiers only.

## Limitations

- The trip-level data is a sample of card taps without card IDs, so full origin–destination trips cannot be built.
- About 56% of taps have no recorded time (all of 2023), so hourly patterns use the remaining taps.

## Data and licence

Data: Dubai Roads and Transport Authority (RTA) and Dubai Data and Statistics Establishment (DDSE), via [Data Dubai](https://data.dubai), used under its open data licence. See [`data/SOURCES.md`](data/SOURCES.md).

**Author:** Hudaif Ubaid · [Portfolio](https://hudaifubaid.github.io/) · [GitHub](https://github.com/HUDAIFUBAID)
