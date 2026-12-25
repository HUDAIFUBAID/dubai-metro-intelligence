"""Dubai Metro Demand Intelligence: interactive app.

  streamlit run app/streamlit_app.py
"""
import os, sys
from pathlib import Path

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

APP = Path(__file__).resolve().parent
ROOT = APP.parent
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")                      # local runs: read the Gemini key from .env
except ImportError:
    pass
DATA = APP / "data" if (APP / "data" / "dim_station.parquet").exists() else ROOT / "data" / "gold"

st.set_page_config(page_title="Dubai Metro Demand Intelligence", page_icon="🚇", layout="wide")
RED, GREEN, BLUE, GREY = "#d62728", "#2ca02c", "#4c72b0", "#8c8c8c"
ORANGE = "#dd8452"


def hour_label(h):
    """5 -> '5am', 17 -> '5pm'."""
    h = int(h)
    return f"{h % 12 or 12}{'am' if h < 12 else 'pm'}"


def show(fig, height=None, **kw):
    """Same clean look for every chart: no toolbar, no accidental zoom, readable hover and legend on top."""
    fig.update_layout(dragmode=False, font=dict(size=13), hoverlabel=dict(font_size=13),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
                      margin=dict(t=95, l=10, r=10, b=10), title=dict(font=dict(size=16), y=0.97, yanchor="top"))
    if height:
        fig.update_layout(height=height)
    return st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "scrollZoom": False}, **kw)


@st.cache_data
def load():
    q = lambda sql: duckdb.sql(sql.replace("{d}", DATA.as_posix())).df()
    stations = q("SELECT * FROM '{d}/dim_station.parquet'")
    official = q("SELECT * FROM '{d}/fct_official_monthly.parquet'")
    official["month"] = pd.to_datetime(official["month"])
    hourly = q("""SELECT hour, weekday IN ('Saturday','Sunday') AS weekend, station,
                         SUM(entries) entries, SUM(exits) exits
                  FROM '{d}/fct_station_hourly.parquet' GROUP BY ALL""")
    forecast = q("SELECT * FROM '{d}/forecast_station_monthly.parquet'")
    forecast["month"] = pd.to_datetime(forecast["month"])
    routes_file = DATA / "station_routes.parquet"
    routes = q("SELECT * FROM '{d}/station_routes.parquet'") if routes_file.exists() else None
    return stations, official, hourly, forecast, routes


stations, official, hourly, forecast, routes = load()
names = stations.set_index("station")["current_name"]
last_month = official["month"].max()

st.title("🚇 Dubai Metro Demand Intelligence")
st.caption(f"Data: Roads and Transport Authority (RTA) and DDSE via [Dubai Data](https://data.dubai) open data, "
           f"official ridership {official['month'].min():%b %Y} to {last_month:%b %Y} plus a sample of card taps. "
           "Built by Hudaif Ubaid · [GitHub](https://github.com/HUDAIFUBAID/dubai-metro-intelligence) · "
           "Independent portfolio project, not affiliated with or endorsed by RTA.")

tab_overview, tab_station, tab_drop, tab_forecast, tab_ask = st.tabs(
    ["Overview", "Station explorer", "2026 drop", "Forecast", "Ask the analyst"])

# ---------------- Overview ----------------
with tab_overview:
    yearly = official.groupby(official["month"].dt.year)["riders"].sum() / 1e6
    full = yearly.loc[:2025]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Riders in 2025", f"{full[2025]:.0f}M", f"{(full[2025]/full[2024]-1)*100:+.1f}% vs 2024")
    c2.metric("Growth 2022 → 2025", f"{(full[2025]/full[2022]-1)*100:+.0f}%")
    c3.metric("Stations", f"{len(stations)}")
    top10 = official[official["month"].dt.year == 2025].groupby("current_name")["riders"].sum().nlargest(10)
    c4.metric("Share of the top 10 stations", f"{top10.sum() / (full[2025]*1e6) * 100:.0f}%")

    growth = full.pct_change() * 100
    fig = go.Figure(go.Bar(x=full.index, y=full.values, marker_color=[RED if y == 2020 else BLUE for y in full.index],
                           text=[f"{v:.0f}M" for v in full.values], textposition="outside", cliponaxis=False,
                           customdata=growth.fillna(0).values,
                           hovertemplate="<b>%{x}</b><br>%{y:.0f} million riders<br>%{customdata:+.1f}% vs year before<extra></extra>"))
    fig.add_annotation(x=2020, y=full[2020], text="COVID", showarrow=True, arrowhead=0, ay=-45, font=dict(color=RED))
    fig.update_layout(title="Riders per year, in millions (2026 is left out: the year is not finished)",
                      xaxis=dict(dtick=1, tickangle=0), yaxis=dict(visible=False, range=[0, full.max() * 1.15]))
    show(fig, 400)

    left, right = st.columns(2)
    with left:
        t = top10.sort_values() / 1e6
        fig = go.Figure(go.Bar(x=t.values, y=t.index, orientation="h", marker_color=BLUE,
                               text=[f"{v:.1f}M" for v in t.values], textposition="outside", cliponaxis=False,
                               hovertemplate="<b>%{y}</b><br>%{x:.2f} million riders in 2025<extra></extra>"))
        fig.update_layout(title="Top 10 stations, riders in 2025", xaxis=dict(visible=False, range=[0, t.max() * 1.2]))
        show(fig, 430)
    with right:
        h = hourly.groupby(["hour", "weekend"])["entries"].sum().reset_index()
        h["share"] = h["entries"] / h.groupby("weekend")["entries"].transform("sum") * 100
        h = h[h["hour"] >= 5]                                  # metro is closed at night
        fig = go.Figure()
        for wk, col, lbl in [(False, BLUE, "Weekday"), (True, ORANGE, "Weekend")]:
            d = h[h["weekend"] == wk]
            fig.add_trace(go.Scatter(x=d["hour"], y=d["share"], name=lbl, mode="lines+markers", line=dict(color=col, width=3),
                                     customdata=[hour_label(x) for x in d["hour"]],
                                     hovertemplate=f"{lbl}, %{{customdata}}: %{{y:.1f}}% of the day's entries<extra></extra>"))
        wd = h[~h["weekend"]].set_index("hour")["share"]
        for hr, txt in [(wd.loc[5:11].idxmax(), "Morning peak"), (wd.loc[14:23].idxmax(), "Evening peak")]:
            fig.add_annotation(x=hr, y=wd[hr], text=f"{txt}<br>{hour_label(hr)}", showarrow=True, arrowhead=0, ay=-35)
        fig.update_layout(title="When riders travel: % of the day's entries by hour",
                          xaxis=dict(tickvals=list(range(5, 24, 3)), ticktext=[hour_label(x) for x in range(5, 24, 3)]),
                          yaxis=dict(ticksuffix="%", range=[0, h["share"].max() * 1.3]), hovermode="x unified")
        show(fig, 430)
        st.caption("From the card-tap sample. Weekend here means Saturday and Sunday.")

    # ---- network map ----
    st.subheader("The network: where riders enter")
    m = stations.merge(official[official["month"].dt.year == 2025].groupby("station")["riders"].sum().rename("riders_2025"),
                       left_on="station", right_index=True)
    m["kind"] = m["lines"].map({"Red": "Red Line", "Green": "Green Line", "Green+Red": "Interchange"})
    m["riders_m"] = m["riders_2025"] / 1e6
    m["rank"] = m["riders_2025"].rank(ascending=False).astype(int)
    style = st.radio("Map style", ["Street map", "Simple map (works offline)"], horizontal=True,
                     help="If the street map stays grey, your network blocks map images: use the simple map.")
    street = style == "Street map"

    def route_paths():
        """Red main line, Red Route 2020 branch and Green line, in station order."""
        if routes is None:
            return []
        r = routes.merge(m[["station", "lat", "lon"]], on="station")
        red = r[r["line"] == "Red"]
        branch_ids = [155, 181, 182, 183, 184, 185, 187]
        return [("Red Line", RED, red[red["location_id"] <= 159].sort_values("location_id")),
                ("Red Line", RED, red[red["location_id"].isin(branch_ids)].set_index("location_id").reindex(branch_ids).dropna().reset_index()),
                ("Green Line", GREEN, r[r["line"] == "Green"].sort_values("location_id"))]

    Trace = go.Scattermap if street else go.Scatter
    xy = (lambda d: dict(lat=d["lat"], lon=d["lon"])) if street else (lambda d: dict(x=d["lon"], y=d["lat"]))
    fig = go.Figure()
    for name, col, path in route_paths():
        fig.add_trace(Trace(**xy(path), mode="lines", line=dict(color=col, width=4), opacity=0.55,
                            hoverinfo="skip", showlegend=False))
    for kind, col in [("Red Line", RED), ("Green Line", GREEN), ("Interchange", "#9467bd")]:
        d = m[m["kind"] == kind]
        fig.add_trace(Trace(**xy(d), mode="markers", name=kind, text=d["current_name"],
                            customdata=d[["riders_m", "rank"]],
                            marker=dict(size=d["riders_2025"] / m["riders_2025"].max() * 40 + 7, color=col, opacity=0.85),
                            hovertemplate="<b>%{text}</b><br>%{customdata[0]:.2f}M riders in 2025 (rank %{customdata[1]})<extra></extra>"))
    # label only stations outside the crowded centre, so labels never pile up
    centre_lat, centre_lon = 25.262, 55.31
    far = m[((m["lat"] - centre_lat).abs() > 0.02) | ((m["lon"] - centre_lon).abs() > 0.03)].nlargest(6, "riders_2025")
    if street:
        fig.add_trace(go.Scattermap(lat=far["lat"], lon=far["lon"], mode="text", text=far["current_name"],
                                    textposition="middle right", textfont=dict(size=12, color="#222"),
                                    hoverinfo="skip", showlegend=False))
        fig.update_layout(map=dict(style="carto-positron", center=dict(lat=25.16, lon=55.25), zoom=9.8))
    else:
        for _, r in far.iterrows():
            fig.add_annotation(x=r["lon"], y=r["lat"], text=r["current_name"], showarrow=False, xshift=14,
                               xanchor="left", font=dict(size=11))
        fig.update_layout(xaxis=dict(visible=False), yaxis=dict(visible=False, scaleanchor="x", scaleratio=1))
    fig.update_layout(height=640, margin=dict(t=10, l=0, r=0, b=0), legend=dict(orientation="h", y=1.02, x=0))

    left, right = st.columns([2.4, 1.2])
    with left:
        event = st.plotly_chart(fig, width="stretch", on_select="rerun", selection_mode="points", key="network_map")
        st.caption("Hover a station for its riders. Click a station to open it in the Station explorer tab. "
                   "Lines show the Red Line, its Route 2020 branch to EXPO (south) and the Green Line.")
    with right:
        st.markdown("**Busiest stations, 2025**")
        st.dataframe(m.sort_values("rank")[["rank", "current_name", "riders_m"]]
                     .rename(columns={"rank": "#", "current_name": "Station", "riders_m": "Riders M"}),
                     hide_index=True, height=600, width="stretch",
                     column_config={"#": st.column_config.NumberColumn(width="small"), "Riders M": st.column_config.NumberColumn(format="%.1f", width="small")})
    try:
        pts = event.selection.points if event else []
    except AttributeError:
        pts = []
    if pts and pts[0].get("text"):
        st.session_state["station_pick"] = pts[0]["text"]
        st.success(f"Selected **{pts[0]['text']}**: open the **Station explorer** tab to see its details.")

    with st.expander("About the data and methods"):
        st.markdown("""
- **Official totals** (riders per station per month) come from RTA / DDSE and match RTA's published yearly figures.
- **Patterns** (hours, morning entries vs exits) come from a sample of about 1M card taps; it is reliable for shares
  (rank correlation 0.999 with official station shares) but not for totals.
- **Station renames** over 10 years were resolved from the data, so each of the 53 stations has one history.
- **Forecasts:** LightGBM with conformal P10-P90 ranges, 7.0% error in a normal-year backtest, two scenarios for 2026-27.
- Full code and notebooks: [GitHub](https://github.com/HUDAIFUBAID/dubai-metro-intelligence).
""")

# ---------------- Station explorer ----------------
with tab_station:
    options = sorted(names.unique())
    if st.session_state.get("station_pick") not in options:
        st.session_state["station_pick"] = "BurJuman"
    choice = st.selectbox("Station", options, key="station_pick")
    sid = names[names == choice].index[0]
    s = official[official["station"] == sid].groupby("month")["riders"].sum().reset_index()
    f = forecast[forecast["station"] == sid]
    row = stations[stations["station"] == sid].iloc[0]
    y25 = s[s["month"].dt.year == 2025]["riders"].sum()
    rank = official[official["month"].dt.year == 2025].groupby("station")["riders"].sum().rank(ascending=False)[sid]
    c1, c2, c3 = st.columns(3)
    c1.metric("Riders in 2025", f"{y25/1e6:.2f}M")
    c2.metric("Rank in 2025", f"{int(rank)} of {len(stations)}")
    c3.metric("Line", row["lines"].replace("Green+Red", "Red + Green"), help="Interchange station" if row["is_interchange"] else None)

    period = st.radio("Show", ["Last 3 years + forecast", "Full history"], horizontal=True, key="station_period")
    if period.startswith("Last"):
        s = s[s["month"] >= s["month"].max() - pd.DateOffset(years=3)]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=s["month"], y=s["riders"] / 1e6, name="Actual", line=dict(color=BLUE, width=3),
                             hovertemplate="Actual: %{y:.2f}M<extra></extra>"))
    for sc, col, lbl in [("recover", GREEN, "Forecast if riders recover"), ("continue", RED, "Forecast if the drop continues")]:
        fig.add_trace(go.Scatter(x=list(f["month"]) + list(f["month"][::-1]),
                                 y=list(f[f"p90_{sc}"] / 1e6) + list(f[f"p10_{sc}"][::-1] / 1e6),
                                 fill="toself", fillcolor=col, opacity=0.15, line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=f["month"], y=f[f"p50_{sc}"] / 1e6, name=lbl, line=dict(color=col, dash="dash", width=2.5),
                                 customdata=f[[f"p10_{sc}", f"p90_{sc}"]].values / 1e6,
                                 hovertemplate=lbl.replace("Forecast if ", "") + ": %{y:.2f}M (likely %{customdata[0]:.2f}–%{customdata[1]:.2f}M)<extra></extra>"))
    if len(f):
        fig.add_vline(x=f["month"].min(), line_dash="dot", line_color=GREY)
        fig.add_annotation(x=f["month"].min(), y=1, yref="paper", text="forecast →", showarrow=False, xanchor="left", yanchor="top")
    fig.update_layout(title=f"{choice}: riders per month, in millions", hovermode="x unified",
                      xaxis=dict(hoverformat="%b %Y"), yaxis=dict(ticksuffix="M", rangemode="tozero"))
    show(fig, 440)
    st.caption("Shaded bands show the likely range (80% of past forecast errors fell inside it).")

    hs = hourly[(hourly["station"] == sid) & (~hourly["weekend"])].groupby("hour")[["entries", "exits"]].sum()
    hs = hs.loc[hs.index >= 5]
    if hs.sum().sum() > 0:
        hs = hs / hs.sum().sum() * 100
        fig = go.Figure()
        for c, col, lbl in [("entries", BLUE, "Entering (tap in)"), ("exits", ORANGE, "Leaving (tap out)")]:
            fig.add_trace(go.Bar(x=hs.index, y=hs[c], name=lbl, marker_color=col,
                                 customdata=[hour_label(x) for x in hs.index],
                                 hovertemplate=f"{lbl.split(' (')[0]} at %{{customdata}}: %{{y:.1f}}% of taps<extra></extra>"))
        fig.update_layout(title=f"{choice}: when people enter and leave on weekdays", barmode="group",
                          xaxis=dict(tickvals=list(range(5, 24, 2)), ticktext=[hour_label(x) for x in range(5, 24, 2)]),
                          yaxis=dict(ticksuffix="%"), hovermode="x unified")
        show(fig, 380)
        am = hourly[(hourly["station"] == sid) & hourly["hour"].between(6, 9)][["entries", "exits"]].sum()
        share = am["exits"] / am.sum() * 100 if am.sum() else 0
        kind = "a workplace station (people arrive in the morning)" if share > 60 else \
               "a home station (people leave in the morning)" if share < 40 else "a mixed station"
        st.info(f"Between 6 and 9am, {share:.0f}% of taps at {choice} are exits, so it behaves like {kind}.")

# ---------------- 2026 drop ----------------
with tab_drop:
    a = official[official["month"].between("2026-03-01", "2026-09-01")].groupby("current_name")["riders"].sum()
    b = official[official["month"].between("2025-03-01", "2025-09-01")].groupby("current_name")["riders"].sum()
    chg = ((a / b - 1) * 100).dropna().sort_values()
    net = (a.sum() / b.sum() - 1) * 100
    st.subheader(f"From March 2026 metro riders fell {abs(net):.0f}% versus a year earlier")
    st.write("RTA reported 12% fewer public transport journeys in the first half of 2026; the press linked it to the "
             "regional conflict (fewer tourists, remote work, distance learning). Tourist and office stations fell most.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Network change", f"{net:.0f}%")
    c2.metric("Biggest fall", chg.index[0], f"{chg.iloc[0]:.0f}%")
    c3.metric("Held up best", chg.index[-1], f"{chg.iloc[-1]:+.0f}%")
    view = st.radio("Show", ["10 biggest falls", "10 that held up best", "All 53 stations"], horizontal=True, key="drop_view")
    d = chg.head(10) if view.startswith("10 biggest") else chg.tail(10) if view.startswith("10 that") else chg
    d = d.sort_values(ascending=not view.startswith("10 that"))   # the most important bar goes on top
    fig = go.Figure(go.Bar(x=d.values, y=d.index, orientation="h",
                           marker_color=[RED if v < net else GREEN if v >= 0 else GREY for v in d.values],
                           text=[f"{v:+.0f}%" for v in d.values], textposition="outside", cliponaxis=False,
                           customdata=[(a[n] - b[n]) / 1e3 for n in d.index],
                           hovertemplate="<b>%{y}</b><br>%{x:+.1f}% vs 2025<br>%{customdata:+,.0f}K riders<extra></extra>"))
    fig.add_vline(x=net, line_dash="dash", line_color=GREY,
                  annotation_text=f"network average {net:.0f}%", annotation_position="top")
    lo, hi = min(d.min(), net, 0), max(d.max(), 0)
    pad = (hi - lo) * 0.15 + 2
    fig.update_layout(title="Change in riders, March–September 2026 vs the same months of 2025",
                      xaxis=dict(ticksuffix="%", range=[lo - pad, hi + pad], zeroline=True),
                      yaxis=dict(autorange="reversed"))
    show(fig, max(380, 28 * len(d) + 120))
    st.caption("Red: fell more than the network. Grey: fell less than the network. Green: grew. Hover a bar for the change in riders.")

# ---------------- Forecast ----------------
with tab_forecast:
    netf = forecast.groupby("month")[[c for c in forecast.columns if c.startswith("p")]].sum() / 1e6
    hist = official[official["month"] >= "2024-10-01"].groupby("month")["riders"].sum() / 1e6
    gap = netf["p50_recover"].sum() - netf["p50_continue"].sum()
    st.subheader(f"Next 12 months: {gap:.0f}M riders depend on whether the 2026 drop ends")
    c1, c2 = st.columns(2)
    c1.metric("If the drop continues", f"{netf['p50_continue'].sum():.0f}M riders")
    c2.metric("If ridership recovers", f"{netf['p50_recover'].sum():.0f}M riders")
    fig = go.Figure(go.Scatter(x=hist.index, y=hist.values, name="Actual", line=dict(color=BLUE, width=3),
                               hovertemplate="Actual: %{y:.1f}M<extra></extra>"))
    for sc, col, lbl in [("recover", GREEN, "If riders recover"), ("continue", RED, "If the drop continues")]:
        fig.add_trace(go.Scatter(x=list(netf.index) + list(netf.index[::-1]),
                                 y=list(netf[f"p90_{sc}"]) + list(netf[f"p10_{sc}"][::-1]), fill="toself",
                                 fillcolor=col, opacity=0.15, line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=netf.index, y=netf[f"p50_{sc}"], name=lbl, line=dict(color=col, dash="dash", width=2.5),
                                 customdata=netf[[f"p10_{sc}", f"p90_{sc}"]].values,
                                 hovertemplate=lbl + ": %{y:.1f}M (likely %{customdata[0]:.1f}–%{customdata[1]:.1f}M)<extra></extra>"))
    fig.add_vline(x=netf.index.min(), line_dash="dot", line_color=GREY)
    fig.add_annotation(x=netf.index.min(), y=1, yref="paper", text="forecast →", showarrow=False, xanchor="left", yanchor="top")
    fig.update_layout(title="Metro riders per month, in millions", hovermode="x unified",
                      xaxis=dict(hoverformat="%b %Y"), yaxis=dict(ticksuffix="M"))
    show(fig, 460)
    st.caption("LightGBM model with 7.0% error when tested on a normal past year. Shaded bands show the likely range "
               "(80% of past forecast errors fell inside it). Hover the chart to read any month.")

# ---------------- Ask the analyst ----------------
with tab_ask:
    st.subheader("Ask a question about the data")
    st.write("Gemini writes a read-only SQL query over the project tables, runs it, and answers. "
             "Every number in the answer is checked against the query result.")
    key = os.getenv("GEMINI_API_KEY")
    try:                                            # online: Streamlit Cloud secrets
        key = key or st.secrets.get("GEMINI_API_KEY")
        if st.secrets.get("GEMINI_MODEL"):
            os.environ.setdefault("GEMINI_MODEL", st.secrets["GEMINI_MODEL"])
    except Exception:
        pass
    if not key:
        st.warning("No Gemini API key set. Add GEMINI_API_KEY to .env (local) or to the app's secrets (online).")
    else:
        os.environ["GEMINI_API_KEY"] = key
        os.environ["GOLD_DIR"] = str(DATA)

        @st.cache_resource
        def analyst():
            from agents.analyst import Analyst
            return Analyst()

        examples = ["Which 5 stations had the most riders in 2025?",
                    "How many riders did the Red Line carry in 2024?",
                    "Which 3 stations lost the biggest share of riders in March-September 2026 compared with March-September 2025?",
                    "Which hour of the day has the most entries on weekdays?"]
        pick = st.selectbox("Try an example, or type your own below", [""] + examples)
        question = st.text_input("Your question", value=pick, max_chars=300)
        if st.button("Ask", type="primary") and question.strip():
            with st.spinner("Thinking..."):
                try:
                    r = analyst().ask(question.strip())
                except Exception as e:
                    r = None
                    st.error(f"Gemini could not answer right now ({str(e)[:150]}). Try again in a minute.")
            if r:
                st.success(r["answer"])
                st.caption("✅ Numbers verified against the data" if r["verified"] else "⚠️ Some numbers could not be verified")
                with st.expander("SQL and data"):
                    st.code(r["sql"] or "-", language="sql")
                    if r["result"] is not None:
                        st.dataframe(r["result"], width="stretch")
