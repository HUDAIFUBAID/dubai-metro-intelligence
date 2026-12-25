# Dubai Metro Demand Intelligence

**🔗 Live app: [dubai-metro-intelligence.streamlit.app](https://dubai-metro-intelligence.streamlit.app/)**

An end-to-end data project on Dubai Metro ridership: a data pipeline from raw RTA card taps to analysis tables, validation against official totals, exploratory analysis, forecasting with uncertainty ranges, causal impact analysis, anomaly detection and timetable optimization. It ends with an AI analyst built on Gemini that answers questions about the data in plain English.

**Status:** All 7 phases done: data engineering, exploration, forecasting, causal analysis, optimization, AI analyst and an interactive Streamlit app (`app/streamlit_app.py`).

## Key findings

**Demand patterns**
1. **Ridership grew 31% from 2022 to 2025** (225M to 295M riders a year) and passed the pre-COVID peak of 204M (2018).
2. **10 of 53 stations take 40% of all entries**, most of them in Deira and Bur Dubai. BurJuman (5.8%) and Union (4.9%), the two interchange stations, lead.
3. **The network peaks at 6pm**, and weekday peaks are about 18% higher than weekend peaks.
4. **Morning taps separate home stations from work stations:** The Gardens, Al Rigga and Salah Al Din send riders out at 6–9am; Creek, Dubai Healthcare City and Al Fardan Exchange receive them.
5. **Demand is seasonal:** winter months run up to 18% above average and summer up to 18% below, with May the lowest.

**Forecasting**
6. **A LightGBM model forecasts monthly station riders with 7.0% error** in a normal-year backtest, beating two baselines, with a P10–P90 range (sized by conformal prediction) that contains the real value 76% of the time.
7. **From March 2026 ridership broke pattern:** about 11% fewer riders than a year earlier, and outside the forecast range. RTA reported a 12% drop in all public transport in H1 2026; the press linked it to the regional conflict (fewer tourists, remote work, distance learning).
8. **Two scenarios for the next 12 months:** about 249M riders if the drop continues and 279M if it ends: about 30M riders depend on the outcome.

**Causal analysis and anomalies**
9. **A full Ramadan month lowers daily riders by about 5%** (95% CI −9.6% to −0.1%), after removing season and growth.
10. **About 33M trips (18% of expected demand) were lost from March to September 2026** against a counterfactual trained on pre-drop data.
11. **Workplace and tourist stations lost the most** (correlation −0.47 between a station's morning arrival share and its 2026 loss); Airport Terminal 1 lost 40%.
12. **The median station took 22 months to recover from COVID**; the airport stations took 31–37 months.
13. **An anomaly detector finds known events automatically:** COVID, Expo 2020 Dubai, the April 2024 floods and the 2026 drop, plus single-station closures.

**Optimization**
14. **A MILP timetable model (SciPy) shows today's trains are enough; the issue is when they run.** Moving trains to the 7–8am and 5–7pm peaks, with the same daily total, removes all overcrowded hours on the Red Line and saves about 1,240 passenger-hours per weekday on the Red Line and 470 on the Green Line versus an even timetable. The result holds across a sensitivity check of the main assumption.

**AI analyst**
15. **A Gemini text-to-SQL analyst answers 15 of 15 benchmark questions correctly, with every number in its answers traced back to the data.** It writes one read-only DuckDB query over the gold tables, retries with the error message when a query fails, and rewrites (or flags) any answer that contains a number not found in the query result.

## How the data was handled

- **Station renames resolved from the data.** Many stations were renamed over 10 years (for example Rashidiya → Centrepoint, Al Fahidi → Sharaf DG). Renames were found where one name's last day of activity is the day before another's first, then checked by line and fare zone. 70 raw name–line pairs map to 53 physical stations; the newest 2025–26 names were matched to the official data by monthly ridership patterns.
- **Validated against official totals.** Station shares in the trip-level sample match official DDSE station totals with a rank correlation of 0.999, and the official yearly totals match RTA's published reports (for example 294.7M riders in 2025).
- **Sample vs totals.** The trip-level file is a sample of taps, so it is used for patterns and shares; the official files are used for volumes.

## Pipeline and notebooks

```
data/raw/        9 open datasets from Data Dubai (not in the repo; see data/SOURCES.md)
   │  pipeline/profile.py        profile the raw taps
   │  pipeline/clean.py          clean, resolve station renames
   ▼
data/silver/     taps.parquet: one row per tap, 53 stations
   │  pipeline/build_gold.py
   ▼
data/gold/       dim_station, fct_station_daily, fct_station_hourly,
                 fct_network_daily, fct_official_monthly
   │
   ├─ notebooks/02_eda.ipynb                 exploratory analysis
   ├─ notebooks/03_forecasting.ipynb         LightGBM forecasts, backtests, ranges, scenarios
   ├─ notebooks/04_causal_anomalies.ipynb    Ramadan effect, 2026 counterfactual, COVID recovery, anomalies
   ├─ notebooks/05_optimization.ipynb        MILP timetable optimization, sensitivity check
   └─ agents/analyst.py + evals/             Gemini text-to-SQL analyst and its benchmark
```

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# download the raw files listed in data/SOURCES.md into data/raw/, then:
python pipeline/clean.py
python pipeline/build_gold.py
```

Then open the notebooks in order (02 to 05) and run all cells.

**AI analyst** (needs a free Gemini API key from [Google AI Studio](https://aistudio.google.com)):

```bash
# create a .env file in the project folder (it is git-ignored):
#   GEMINI_API_KEY=your_key
#   GEMINI_MODEL=gemini-3.5-flash-lite
python pipeline/test_gemini.py                          # check the key works
python -m agents.ask "Which 5 stations had the most riders in 2025?"
python -m evals.run_evals                               # 15-question benchmark -> evals/results.csv
```

## Roadmap

| Phase | What | Status |
|---|---|---|
| 1 | Data engineering: ingestion, cleaning, station renames, gold tables, validation | ✅ |
| 2 | Exploratory analysis | ✅ |
| 3 | Forecasting: monthly riders per station with uncertainty ranges, backtests, scenarios | ✅ |
| 4 | Causal analysis of events, anomaly detection | ✅ |
| 5 | Train frequency optimization (MILP) | ✅ |
| 6 | AI analyst: Gemini text-to-SQL with a read-only guard, number checking and a 15-question benchmark | ✅ |
| 7 | Streamlit app: overview, station map, station explorer, 2026 drop, forecast, AI analyst | ✅ |

## Tech stack

Python, SQL, DuckDB, pandas, Parquet, matplotlib, seaborn, plotly, LightGBM, conformal prediction, statsmodels, SciPy (MILP). Gemini API (google-genai). Planned: Streamlit, deployment. Zero-cost: open data, open-source tools and free tiers only.

## Limitations

- The trip-level data is a sample of card taps without card IDs, so full origin–destination trips cannot be built.
- About 56% of taps have no recorded time (all of 2023), so hourly patterns use the remaining taps.
- RTA's hourly timetable is not public, so the optimization compares against an even timetable; two load assumptions are tested in a sensitivity check.
- Counterfactuals assume the pre-2026 pattern would have continued.

## Data and licence

Data: Dubai Roads and Transport Authority (RTA) and Dubai Data and Statistics Establishment (DDSE), via [Data Dubai](https://data.dubai), used under its open data licence. See [`data/SOURCES.md`](data/SOURCES.md).

*Independent portfolio project. Not affiliated with or endorsed by RTA or DDSE.*

**Author:** Hudaif Ubaid · [Portfolio](https://hudaifubaid.github.io/) · [GitHub](https://github.com/HUDAIFUBAID)
