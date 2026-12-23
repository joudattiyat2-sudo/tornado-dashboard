"""US Tornadoes 1950-2022 - Interactive Dashboard (Course Project, Stage 2)

Student: Joud Atiyat (ID 202220180)  |  Instructor: Dr. Mohammad Arafeh  |  University of Petra
Data: NOAA Storm Prediction Center tornado records (TidyTuesday 2023-05-16), cleaned in Stage 1.

Linked views
  * Sidebar controls filter every chart (years, region, states, strength, months, deadly only).
  * Drag a box on the yearly chart  -> every other view zooms to that period.
  * Click a bar / a state on the map -> every other view is limited to those states.
"""
import calendar

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ----------------------------------------------------------------------------- page + style
st.set_page_config(page_title="US Tornadoes 1950-2022 | Joud Atiyat", page_icon="🌪️", layout="wide")

BLUE, ORANGE, AQUA, GREY = "#2a78d6", "#eb6834", "#1baf7a", "#8a8985"
INK, INK2 = "#1f1f1e", "#52514e"
STRENGTH_ORDER = ["Weak (F/EF 0-1)", "Strong (F/EF 2-3)", "Violent (F/EF 4-5)"]
STRENGTH_COLORS = {"Weak (F/EF 0-1)": "#9ec5f0", "Strong (F/EF 2-3)": "#2a78d6", "Violent (F/EF 4-5)": "#0a2f63"}
MAG_COLORS = {"0": "#c6dbf3", "1": "#9ec5f0", "2": "#5b9be0", "3": "#2a78d6", "4": "#1a4f95", "5": "#0a2f63"}
REGION_COLORS = {"South": BLUE, "Midwest": ORANGE, "West": AQUA, "Northeast": GREY, "Territories": "#c9c8c3"}
MONTHS = list(calendar.month_abbr)[1:]

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem; max-width: 1400px;}
      h1, h2, h3 {letter-spacing: -0.01em;}
      div[data-testid="stMetric"] {background:#f6f5f2; border-radius:10px; padding:10px 14px;}
      div[data-testid="stMetricValue"] {font-size: 1.7rem;}
      .id-badge {background:#fdeee7; border-left:4px solid #eb6834; padding:8px 14px; border-radius:6px; margin-bottom:8px;}
    </style>
    """,
    unsafe_allow_html=True,
)


def style(fig, height=380, legend=True):
    """One consistent look for every Plotly chart."""
    fig.update_layout(
        height=height, template="simple_white", font=dict(color=INK2, size=12),
        title=dict(font=dict(size=15, color=INK), x=0.0, xanchor="left"),
        margin=dict(l=10, r=10, t=55, b=10), hoverlabel=dict(bgcolor="white", font_size=12),
        showlegend=legend, legend=dict(orientation="h", y=-0.18, x=0, title_text=""),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e6e5e1")
    return fig


# ----------------------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading tornado records...")
def load_data() -> pd.DataFrame:
    d = pd.read_csv("data/tornadoes_clean.csv.gz")
    d["date"] = pd.to_datetime(d["date"])
    d["mag_label"] = d["mag"].map(lambda m: "Unrated" if pd.isna(m) else str(int(m)))
    d["strength"] = d["strength"].fillna("Unrated")
    return d


df = load_data()
YEAR_MIN, YEAR_MAX = int(df["yr"].min()), int(df["yr"].max())

# ----------------------------------------------------------------------------- session state for cross-filtering
ss = st.session_state
ss.setdefault("reset_n", 0)          # bumping this resets the chart selections (new widget keys)
YEAR_KEY, STATE_KEY = f"yearly_{ss.reset_n}", f"states_{ss.reset_n}"


def selected_years():
    ev = ss.get(YEAR_KEY)
    try:
        box = ev.selection.box
        if box:
            lo, hi = box[0]["x"]
            return int(round(min(lo, hi))), int(round(max(lo, hi)))
    except Exception:
        pass
    return None


def selected_states():
    ev = ss.get(STATE_KEY)
    try:
        pts = ev.selection.points
        return sorted({p["customdata"][0] for p in pts}) if pts else []
    except Exception:
        return []


# ----------------------------------------------------------------------------- sidebar controls
st.sidebar.title("🌪️ Filters")
st.sidebar.caption("These controls filter every chart in the app.")
years = st.sidebar.slider("Years", YEAR_MIN, YEAR_MAX, (YEAR_MIN, YEAR_MAX))
regions = st.sidebar.multiselect("Region", ["South", "Midwest", "West", "Northeast", "Territories"],
                                 default=["South", "Midwest", "West", "Northeast", "Territories"])
state_pool = sorted(df.loc[df["region"].isin(regions), "st"].unique())
states = st.sidebar.multiselect("States (empty = all)", state_pool)
strengths = st.sidebar.multiselect("Strength", STRENGTH_ORDER + ["Unrated"], default=STRENGTH_ORDER + ["Unrated"])
months = st.sidebar.multiselect("Months", MONTHS, default=MONTHS)
deadly_only = st.sidebar.checkbox("Deadly tornadoes only (1+ death)")
measure = st.sidebar.selectbox("Measure shown on maps and bars",
                               ["Tornadoes (count)", "Deaths", "Injuries", "Property loss (USD million)"])
MEASURE_COL = {"Tornadoes (count)": None, "Deaths": "fat", "Injuries": "inj", "Property loss (USD million)": "loss_musd"}[measure]

yr_sel, st_sel = selected_years(), selected_states()
if yr_sel or st_sel:
    st.sidebar.info(
        "Cross-filter active: "
        + (f"years {yr_sel[0]}-{yr_sel[1]}" if yr_sel else "")
        + (" · " if yr_sel and st_sel else "")
        + (f"states {', '.join(st_sel)}" if st_sel else "")
    )
if st.sidebar.button("Clear chart selections", width="stretch"):
    ss.reset_n += 1
    st.rerun()

# filtered frames: `base` ignores chart selections (used by the two selector charts), `data` applies everything
mask = (df["yr"].between(*years) & df["region"].isin(regions) & df["strength"].isin(strengths) & df["month_name"].isin(months))
if states:
    mask &= df["st"].isin(states)
if deadly_only:
    mask &= df["fat"] > 0
base = df[mask]
data = base
if yr_sel:
    data = data[data["yr"].between(*yr_sel)]
if st_sel:
    data = data[data["st"].isin(st_sel)]


def agg(frame, by):
    """Group by `by` using the sidebar measure."""
    if MEASURE_COL is None:
        return frame.groupby(by, observed=True).size().rename("value").reset_index()
    return frame.groupby(by, observed=True)[MEASURE_COL].sum().rename("value").reset_index()


# ----------------------------------------------------------------------------- header
st.title("US Tornadoes 1950-2022: Interactive Dashboard")
st.caption("Course Project · Stage 2 · Joud Atiyat (202220180) · Instructor: Dr. Mohammad Arafeh · University of Petra")

if data.empty:
    st.warning("No tornadoes match these filters. Widen the filters in the sidebar or press 'Clear chart selections'.")
    st.stop()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Tornadoes", f"{len(data):,}")
k2.metric("Deaths", f"{int(data['fat'].sum()):,}")
k3.metric("Injuries", f"{int(data['inj'].sum()):,}")
k4.metric("Violent (F/EF 4-5)", f"{int((data['strength'] == 'Violent (F/EF 4-5)').sum()):,}")
k5.metric("Property loss", f"${data['loss_musd'].sum():,.0f}M", help="Only records with a reported loss (about 60%).")

with st.expander("How to use this dashboard"):
    st.markdown(
        "- **Sidebar**: years, region, states, strength, months, deadly-only and the measure shown on maps/bars.\n"
        "- **Linked views**: on the *Trends* tab drag a **box on the yearly chart** to zoom every view to those years, "
        "and **click bars** in the state chart (shift-click for several) to limit every view to those states. "
        "Use *Clear chart selections* to reset.\n"
        "- **Hover** any mark for exact values; use the camera icon on a chart to save it as an image.\n"
        "- Hour of day is the *reported* time (99.96% of records use the Central-time code), not local clock time."
    )

tab_trend, tab_when, tab_where, tab_dmg, tab_me, tab_data = st.tabs(
    ["📈 Trends & states", "🕒 When", "🗺️ Where", "💥 Strength & damage", "⭐ Individual component", "📄 Data"]
)

# ============================================================================= TAB 1: trends & states
with tab_trend:
    c1, c2 = st.columns([3, 2])
    with c1:
        # Stage 1 chart #1 made interactive: tornadoes per year (line) with year-range brushing
        by_year = (base.groupby("yr").size().rename("n").reset_index() if MEASURE_COL is None
                   else base.groupby("yr")[MEASURE_COL].sum().rename("n").reset_index())
        fig = go.Figure(go.Scatter(x=by_year["yr"], y=by_year["n"], mode="lines+markers",
                                   line=dict(color=BLUE, width=2.5), marker=dict(size=5),
                                   hovertemplate="%{x}: %{y:,.0f}<extra></extra>", name=measure))
        fig.update_layout(dragmode="select", selectdirection="h")
        peak = by_year.loc[by_year["n"].idxmax()]
        fig.add_annotation(x=peak["yr"], y=peak["n"], text=f"Peak {int(peak['yr'])}: {peak['n']:,.0f}",
                           showarrow=True, arrowhead=2, ax=-60, ay=-25, font=dict(color=ORANGE, size=12), arrowcolor=ORANGE)
        style(fig, 360, legend=False).update_layout(title=f"{measure} per year  (drag a box to zoom the other views)")
        st.plotly_chart(fig, key=YEAR_KEY, on_select="rerun", selection_mode=("box",), width="stretch")
    with c2:
        # Stage 1 chart #2 made interactive: top states bar, click to filter
        top = agg(base if not yr_sel else base[base["yr"].between(*yr_sel)], "st").nlargest(10, "value")
        top["region"] = top["st"].map(df.drop_duplicates("st").set_index("st")["region"])
        fig = px.bar(top.sort_values("value"), x="value", y="st", orientation="h", color="region",
                     color_discrete_map=REGION_COLORS, custom_data=["st"],
                     labels={"value": measure, "st": "State"})
        fig.update_traces(hovertemplate="%{y}: %{x:,.0f}<extra></extra>")
        style(fig, 360).update_layout(title="Top 10 states  (click bars to filter)", yaxis_title=None, xaxis_title=None)
        st.plotly_chart(fig, key=STATE_KEY, on_select="rerun", selection_mode=("points",), width="stretch")

    c3, c4 = st.columns(2)
    with c3:
        # stacked bars by decade and strength
        dec = data.groupby(["decade", "strength"]).size().rename("n").reset_index()
        fig = px.bar(dec, x="decade", y="n", color="strength", color_discrete_map={**STRENGTH_COLORS, "Unrated": "#d9d8d3"},
                     category_orders={"strength": STRENGTH_ORDER + ["Unrated"]}, labels={"n": "Tornadoes", "decade": "Decade"})
        style(fig, 340).update_layout(title="Tornadoes by decade and strength", barmode="stack", xaxis_title=None)
        fig.update_traces(marker_line_color="white", marker_line_width=1.5)
        st.plotly_chart(fig, width="stretch")
    with c4:
        reg = data.groupby(["yr", "region"]).size().rename("n").reset_index()
        fig = px.line(reg, x="yr", y="n", color="region", color_discrete_map=REGION_COLORS, labels={"n": "Tornadoes", "yr": "Year"})
        style(fig, 340).update_layout(title="Tornadoes per year by region", xaxis_title=None)
        st.plotly_chart(fig, width="stretch")

# ============================================================================= TAB 2: when
with tab_when:
    w1, w2 = st.columns([3, 2])
    with w1:
        # Stage 1 heatmap made interactive: month x hour
        hm = data.groupby(["month_name", "hour_reported"]).size().rename("n").reset_index()
        piv = hm.pivot(index="month_name", columns="hour_reported", values="n").reindex(index=MONTHS, columns=range(24)).fillna(0)
        fig = go.Figure(go.Heatmap(z=piv.values, x=list(range(24)), y=MONTHS, colorscale="Blues",
                                   hovertemplate="%{y}, hour %{x}:00 → %{z:,.0f} tornadoes<extra></extra>",
                                   colorbar=dict(title="Tornadoes")))
        fig.update_yaxes(autorange="reversed")
        style(fig, 400, legend=False).update_layout(title="When do tornadoes occur? Month × reported hour",
                                                    xaxis_title="Reported hour of day (Central-time convention)")
        st.plotly_chart(fig, width="stretch")
    with w2:
        m = data.groupby(["month_name", "strength"]).size().rename("n").reset_index()
        fig = px.bar(m, x="month_name", y="n", color="strength", color_discrete_map={**STRENGTH_COLORS, "Unrated": "#d9d8d3"},
                     category_orders={"month_name": MONTHS, "strength": STRENGTH_ORDER + ["Unrated"]}, labels={"n": "Tornadoes", "month_name": ""})
        fig.update_traces(marker_line_color="white", marker_line_width=1.5)
        style(fig, 400).update_layout(title="Tornadoes by month", barmode="stack")
        st.plotly_chart(fig, width="stretch")
    hr = data.groupby("hour_reported").size().rename("n").reset_index()
    fig = px.area(hr, x="hour_reported", y="n", labels={"n": "Tornadoes", "hour_reported": "Reported hour"}, color_discrete_sequence=[BLUE])
    style(fig, 280, legend=False).update_layout(title="Tornadoes by reported hour")
    st.plotly_chart(fig, width="stretch")

# ============================================================================= TAB 3: where
with tab_where:
    mp1, mp2 = st.columns(2)
    with mp1:
        sm = agg(data, "st")
        fig = px.choropleth(sm, locations="st", locationmode="USA-states", color="value", scope="usa",
                            color_continuous_scale="Blues", labels={"value": measure, "st": "State"})
        fig.update_traces(hovertemplate="%{location}: %{z:,.0f}<extra></extra>")
        style(fig, 430, legend=False).update_layout(title=f"{measure} by state", coloraxis_colorbar=dict(title=""),
                                                    geo=dict(bgcolor="rgba(0,0,0,0)"))
        st.plotly_chart(fig, width="stretch")
    with mp2:
        n_pts = 6000
        pts = data.dropna(subset=["slat", "slon"])
        pts = pts[pts["slon"].between(-130, -60) & pts["slat"].between(20, 55)]
        # keep every violent tornado, sample the rest so the map stays fast
        keep = pts[pts["strength"] == "Violent (F/EF 4-5)"]
        rest = pts[pts["strength"] != "Violent (F/EF 4-5)"]
        pts = pd.concat([keep, rest.sample(min(len(rest), max(n_pts - len(keep), 0)), random_state=1)])
        fig = px.scatter_geo(pts, lat="slat", lon="slon", color="strength", scope="usa",
                             color_discrete_map={**STRENGTH_COLORS, "Unrated": "#d9d8d3"},
                             category_orders={"strength": STRENGTH_ORDER + ["Unrated"]},
                             hover_data={"date": "|%Y-%m-%d", "st": True, "mag": True, "fat": True, "inj": True, "slat": False, "slon": False})
        fig.update_traces(marker=dict(size=4, opacity=0.65))
        style(fig, 430).update_layout(title=f"Where they touch down  (violent tornadoes always shown; others sampled, {len(pts):,} points)",
                                      geo=dict(bgcolor="rgba(0,0,0,0)"))
        st.plotly_chart(fig, width="stretch")
    rg = data.groupby(["region", "month_name"]).size().rename("n").reset_index()
    fig = px.line(rg, x="month_name", y="n", color="region", color_discrete_map=REGION_COLORS, markers=True,
                  category_orders={"month_name": MONTHS}, labels={"n": "Tornadoes", "month_name": ""})
    style(fig, 300).update_layout(title="Seasonal peak differs by region")
    st.plotly_chart(fig, width="stretch")

# ============================================================================= TAB 4: strength & damage
with tab_dmg:
    d1, d2 = st.columns(2)
    rated = data.dropna(subset=["mag"]).copy()
    rated["mag_label"] = rated["mag"].astype(int).astype(str)
    with d1:
        # Stage 1 box plot made interactive
        fig = px.box(rated.dropna(subset=["len"]).query("len > 0"), x="mag_label", y="len", log_y=True, color="mag_label",
                     color_discrete_map=MAG_COLORS, category_orders={"mag_label": list("012345")},
                     labels={"len": "Path length (miles, log scale)", "mag_label": "F/EF rating"}, points=False)
        style(fig, 400, legend=False).update_layout(title="Stronger tornadoes travel farther")
        st.plotly_chart(fig, width="stretch")
    with d2:
        sc = rated.dropna(subset=["len", "wid"]).query("len > 0")
        sc = sc.sample(min(len(sc), 5000), random_state=2)
        fig = px.scatter(sc, x="len", y="wid", color="mag_label", log_x=True, log_y=True, color_discrete_map=MAG_COLORS,
                         category_orders={"mag_label": list("012345")}, opacity=0.6,
                         labels={"len": "Path length (miles)", "wid": "Path width (yards)", "mag_label": "F/EF"},
                         hover_data=["st", "date", "fat", "inj"])
        style(fig, 400).update_layout(title="Length vs width (random sample of 5,000, both axes log scale)")
        st.plotly_chart(fig, width="stretch")
    e1, e2 = st.columns(2)
    with e1:
        dm = data.groupby("decade")[["fat", "inj"]].sum().reset_index().melt("decade", var_name="what", value_name="n")
        dm["what"] = dm["what"].map({"fat": "Deaths", "inj": "Injuries"})
        fig = px.bar(dm, x="decade", y="n", color="what", barmode="group", color_discrete_map={"Deaths": ORANGE, "Injuries": BLUE},
                     labels={"n": "People", "decade": ""})
        style(fig, 340).update_layout(title="Deaths and injuries by decade")
        st.plotly_chart(fig, width="stretch")
    with e2:
        corr = rated[["mag", "len", "wid", "area_sq_mi", "fat", "inj", "loss_musd"]].corr(method="spearman")
        names = ["Magnitude", "Length", "Width", "Area", "Deaths", "Injuries", "Loss"]
        fig = go.Figure(go.Heatmap(z=corr.values, x=names, y=names, zmin=-1, zmax=1, colorscale="RdBu_r",
                                   text=np.round(corr.values, 2), texttemplate="%{text}", hovertemplate="%{x} vs %{y}: %{z:.2f}<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        style(fig, 340, legend=False).update_layout(title="Spearman correlation (rated tornadoes)")
        st.plotly_chart(fig, width="stretch")

# ============================================================================= TAB 5: individual component
with tab_me:
    st.markdown('<div class="id-badge"><b>Individual component · Joud Atiyat · ID 202220180</b></div>', unsafe_allow_html=True)
    st.subheader("Joud Atiyat (202220180) - Who carries the harm? Share of tornadoes vs share of deaths, injuries or loss")
    st.caption("Question: how much of the damage is caused by the few strongest tornadoes? "
               "This view ignores the sidebar strength/measure choices so the comparison is always complete, "
               "but it follows the year, region, state and month filters and the chart cross-filters.")

    i1, i2, i3 = st.columns([1, 1, 1])
    harm_name = i1.radio("Harm measure", ["Deaths", "Injuries", "Property loss"], horizontal=True)
    group_by = i2.selectbox("Group tornadoes by", ["Strength class", "F/EF rating (0-5)", "Region", "Season"])
    era = i3.selectbox("Rating scale era", ["All years", "F scale (1950-2006)", "EF scale (2007-2022)"])
    harm_col = {"Deaths": "fat", "Injuries": "inj", "Property loss": "loss_musd"}[harm_name]

    mine = df[(df["yr"].between(*years)) & df["region"].isin(regions) & df["month_name"].isin(months)
              & (df["st"].isin(states) if states else True)]
    if yr_sel:
        mine = mine[mine["yr"].between(*yr_sel)]
    if st_sel:
        mine = mine[mine["st"].isin(st_sel)]
    if era != "All years":
        mine = mine[mine["scale_era"] == era]
    mine = mine.copy()
    mine["rating"] = mine["mag"].map(lambda m: "Unrated" if pd.isna(m) else f"F/EF {int(m)}")
    key = {"Strength class": "strength", "F/EF rating (0-5)": "rating", "Region": "region", "Season": "season"}[group_by]
    if key in ("strength", "rating"):
        mine = mine[mine["strength"] != "Unrated"]              # harm share is only meaningful among rated tornadoes
    mine = mine[mine[harm_col].notna()] if harm_col == "loss_musd" else mine

    if mine.empty or mine[harm_col].sum() == 0:
        st.info("Nothing to show for this combination. Try 'All years' or a wider set of filters.")
    else:
        g = mine.groupby(key).agg(tornadoes=("om", "size"), harm=(harm_col, "sum")).reset_index()
        g["Share of tornadoes"] = g["tornadoes"] / g["tornadoes"].sum() * 100
        g[f"Share of {harm_name.lower()}"] = g["harm"] / g["harm"].sum() * 100
        order = {"strength": STRENGTH_ORDER, "rating": [f"F/EF {i}" for i in range(6)],
                 "region": ["South", "Midwest", "West", "Northeast", "Territories"], "season": ["Winter", "Spring", "Summer", "Autumn"]}[key]
        g[key] = pd.Categorical(g[key], categories=order, ordered=True)
        g = g.sort_values(key)
        long = g.melt(id_vars=[key, "tornadoes", "harm"], value_vars=["Share of tornadoes", f"Share of {harm_name.lower()}"],
                      var_name="measure", value_name="pct")
        fig = px.bar(long, x=key, y="pct", color="measure", barmode="group",
                     color_discrete_map={"Share of tornadoes": BLUE, f"Share of {harm_name.lower()}": ORANGE},
                     labels={"pct": "% of total", key: group_by}, text=long["pct"].map(lambda v: f"{v:.1f}%"),
                     custom_data=["tornadoes", "harm"])
        fig.update_traces(hovertemplate="%{x}<br>%{y:.1f}% of total<br>%{customdata[0]:,.0f} tornadoes · %{customdata[1]:,.0f} " + harm_name.lower() + "<extra></extra>",
                          textposition="outside", cliponaxis=False)
        style(fig, 430).update_layout(title=f"Joud Atiyat (202220180): share of tornadoes vs share of {harm_name.lower()} by {group_by.lower()}",
                                      yaxis_ticksuffix="%", xaxis_title=None)
        st.plotly_chart(fig, width="stretch")

        # the headline insight, computed from whatever is currently selected
        top_row = g.sort_values("harm", ascending=False).iloc[0]
        st.success(
            f"**Insight:** {top_row[key]} tornadoes are {top_row['Share of tornadoes']:.1f}% of the selected tornadoes "
            f"but account for {top_row[f'Share of {harm_name.lower()}']:.1f}% of {harm_name.lower()}."
        )

    st.markdown("##### Deadliest tornadoes in the current selection")
    n_top = st.slider("Show the top N by deaths", 5, 25, 10, key="topn")
    t = mine.nlargest(n_top, "fat")[["date", "st", "mag", "fat", "inj", "loss_musd", "len", "wid"]].copy()
    t["date"] = t["date"].dt.strftime("%Y-%m-%d")
    t.columns = ["Date", "State", "F/EF", "Deaths", "Injuries", "Loss (USD M)", "Path length (mi)", "Path width (yd)"]
    st.dataframe(t, hide_index=True, width="stretch")

# ============================================================================= TAB 6: data
with tab_data:
    st.write(f"{len(data):,} tornadoes match the current filters and chart selections.")
    show = ["date", "st", "region", "mag", "strength", "fat", "inj", "loss_musd", "len", "wid", "hour_reported"]
    st.dataframe(data[show].sort_values("date", ascending=False).head(1000), hide_index=True, width="stretch")
    st.caption("Showing the 1,000 most recent matching rows. The download below contains all matching rows.")
    st.download_button("Download filtered data (CSV)", data[show].to_csv(index=False).encode(), "tornadoes_filtered.csv", "text/csv")
    st.caption("Source: NOAA Storm Prediction Center via TidyTuesday (2023-05-16). Cleaning steps are documented in the Stage 1 notebook.")
