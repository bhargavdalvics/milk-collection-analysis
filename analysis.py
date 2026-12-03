"""
analysis.py — every analysis lives here as a plain Python function.
build_website.py runs these functions on the CSV files and saves their charts, tables and
source code for the website, so the audience sees exactly which Python produced each result.
"""
import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

PALETTE = ["#1f4e79", "#e07b39", "#2e8b57", "#c0392b", "#7d5ba6", "#c9a227", "#17a2b8", "#8c564b"]
SEASON_COLORS = {"Off-Season": "#2e8b57", "Wedding Season": "#e07b39", "Other / Transition": "#9aa5b1"}
MILK_REQUIRED = {"Date", "Shift", "Village", "Farmer_ID", "Quantity_L", "Fat_Pct", "SNF_Pct", "Rate_per_L"}


# ============================================================================================
# DATA PREPARATION
# ============================================================================================
def is_milk_dataset(df):
    """A dataset is treated as milk-collection data if it has the core columns."""
    return MILK_REQUIRED.issubset(df.columns)


def parse_mixed_dates(s):
    """Parse YYYY-MM-DD, DD-MM-YYYY and DD/MM/YYYY (day-first) safely."""
    s = s.astype(str).str.strip()
    out = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        out = out.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))
    return out


def prepare_milk(df, calendar=None):
    """Light preparation so ANY milk file (raw or clean) can be analysed:
    standardise labels, convert numbers, add derived columns if they are missing."""
    d = df.copy()
    d["Date"] = parse_mixed_dates(d["Date"])
    d = d.dropna(subset=["Date"])
    d = d[d["Date"].dt.year.between(2000, 2100)]
    shift_map = {"morning": "Morning", "m": "Morning", "morn": "Morning",
                 "evening": "Evening", "e": "Evening", "eve": "Evening"}
    d["Shift"] = d["Shift"].astype(str).str.strip().str.lower().map(shift_map)
    if "Milk_Type" in d:
        d["Milk_Type"] = d["Milk_Type"].astype(str).str.strip().str.lower().map(
            {"cow": "Cow", "c": "Cow", "buffalo": "Buffalo", "buff": "Buffalo", "b": "Buffalo"}).fillna("Unknown")
    else:
        d["Milk_Type"] = "Unknown"
    d["Village"] = d["Village"].astype(str).str.strip().str.title()
    for c in ["Quantity_L", "Fat_Pct", "SNF_Pct", "Added_Water_Pct", "Rate_per_L", "Amount_Rs"]:
        if c in d:
            d[c] = pd.to_numeric(d[c].astype(str).str.replace("Rs", "", regex=False).str.strip(), errors="coerce")
    d = d.dropna(subset=["Shift", "Quantity_L", "Fat_Pct", "SNF_Pct"])
    # defaults for optional columns
    if "Dairy_Union" not in d: d["Dairy_Union"] = "All"
    if "Status" not in d: d["Status"] = "Accepted"
    if "Added_Water_Pct" not in d: d["Added_Water_Pct"] = np.nan
    if "Amount_Rs" not in d: d["Amount_Rs"] = d["Quantity_L"] * d["Rate_per_L"]
    # season information
    if "Season_Type" not in d or "Wedding_Intensity" not in d:
        if calendar is not None:
            cal = calendar.copy()
            cal["Date"] = pd.to_datetime(cal["Date"])
            keep = [c for c in ["Date", "Season_Period", "Wedding_Intensity", "Agri_Season", "Festival"] if c in cal]
            d = d.drop(columns=[c for c in keep if c != "Date" and c in d]).merge(cal[keep], on="Date", how="left")
        if "Season_Period" not in d or d["Season_Period"].isna().all():
            wedding_months = {11: "Wedding Season", 12: "Wedding Season", 1: "Wedding Season", 2: "Wedding Season",
                              4: "Wedding Season", 5: "Wedding Season", 7: "Off-Season", 8: "Off-Season",
                              9: "Off-Season", 10: "Off-Season"}
            d["Season_Period"] = d["Date"].dt.month.map(wedding_months).fillna("Other")
        if "Wedding_Intensity" not in d:
            d["Wedding_Intensity"] = d["Season_Period"].str.contains("Wedding").astype(float)
        d["Season_Type"] = np.select(
            [d["Season_Period"].astype(str).str.contains("Wedding Season"),
             d["Season_Period"].astype(str).str.contains("Off-Season")],
            ["Wedding Season", "Off-Season"], default="Other / Transition")
    d["Season_Period"] = d.get("Season_Period", "Unknown")
    d["Wedding_Intensity"] = d["Wedding_Intensity"].fillna(0)
    d["Year_Month"] = d["Date"].dt.strftime("%Y-%m")
    d["Month"] = d["Date"].dt.month
    d["Total_Solids_Pct"] = d["Fat_Pct"] + d["SNF_Pct"]
    d["Fat_Kg"] = d["Quantity_L"] * 1.03 * d["Fat_Pct"] / 100
    d["Adulteration_Flag"] = np.where(d["Added_Water_Pct"] > 5, "Suspected", "OK")
    return d.reset_index(drop=True)


def file_inventory(folder):
    """List every CSV in the data folder with its size, rows and columns."""
    rows = []
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith(".csv"):
            p = os.path.join(folder, f)
            head = pd.read_csv(p, nrows=5)
            with open(p, "rb") as fh:
                n = sum(1 for _ in fh) - 1
            rows.append(dict(File=f, Rows=n, Columns=head.shape[1], Size_MB=round(os.path.getsize(p) / 1e6, 2),
                             Column_Names=", ".join(head.columns[:8]) + (" …" if head.shape[1] > 8 else "")))
    return pd.DataFrame(rows)


def raw_quality_report(raw):
    """Count every data-quality problem in the RAW file (read with dtype=str)."""
    checks = []
    def add(name, n): checks.append(dict(Issue=name, Rows=int(n)))
    add("Exact duplicate rows", raw.duplicated().sum())
    if "Farmer_ID" in raw:
        add("Test entries (Farmer_ID = TEST)", raw.Farmer_ID.str.upper().eq("TEST").sum())
        add("Non-standard Farmer_ID (F-0012, f0012, 12)", (~raw.Farmer_ID.str.fullmatch(r"F\d{4}", na=False)).sum())
    if "Date" in raw:
        add("Date not in YYYY-MM-DD format", (~raw.Date.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)).sum())
        add("Impossible year (e.g. 2062)", raw.Date.str.contains("2062", na=False).sum())
    if "Shift" in raw:
        add("Non-standard Shift label", (~raw.Shift.isin(["Morning", "Evening"])).sum())
    if "Milk_Type" in raw:
        add("Non-standard Milk_Type label", (~raw.Milk_Type.isin(["Cow", "Buffalo"])).sum())
    if "Village" in raw:
        good = raw.Village.str.fullmatch(r"[A-Z][a-z]+", na=False)
        add("Village typo / case / whitespace / blank", (~good).sum())
    num = lambda c: pd.to_numeric(raw[c], errors="coerce")
    if "Fat_Pct" in raw: add("Fat % > 15 (decimal point missing)", (num("Fat_Pct") > 15).sum())
    if "SNF_Pct" in raw: add("SNF % > 15 (decimal point missing)", (num("SNF_Pct") > 15).sum())
    if "Fat_Pct" in raw: add("Fat % = 0 (analyser glitch)", (num("Fat_Pct") == 0).sum())
    if "Quantity_L" in raw:
        q = num("Quantity_L")
        add("Quantity ≥ 1000 (entered in ml)", (q >= 1000).sum())
        add("Negative quantity", (q < 0).sum())
        add("Quantity 300–999 L (extreme outlier)", q.between(300, 999).sum())
    if "Rate_per_L" in raw: add("Rate stored as text ('Rs 52.3')", raw.Rate_per_L.str.contains("Rs", na=False).sum())
    rep = pd.DataFrame(checks)
    missing = raw.isna().sum().rename("Missing").reset_index().rename(columns={"index": "Column"})
    return rep[rep.Rows > 0].sort_values("Rows", ascending=False), missing[missing.Missing > 0]


# ============================================================================================
# MEMBER 2 — TRENDS, SEASONS, SHIFTS
# ============================================================================================
def daily_trend(d):
    """Daily litres with a 7-day moving average, wedding intensity shaded behind."""
    daily = d.groupby("Date").agg(Litres=("Quantity_L", "sum"),
                                  Wedding=("Wedding_Intensity", "mean")).reset_index()
    daily["Avg_7d"] = daily["Litres"].rolling(7, min_periods=1).mean()
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=daily.Date, y=daily.Wedding, name="Wedding intensity",
                         marker_color="rgba(224,123,57,0.28)", marker_line_width=0), secondary_y=True)
    fig.add_trace(go.Scatter(x=daily.Date, y=daily.Litres, name="Daily litres",
                             line=dict(color="#a9c1d9", width=1)), secondary_y=False)
    fig.add_trace(go.Scatter(x=daily.Date, y=daily.Avg_7d, name="7-day average",
                             line=dict(color="#1f4e79", width=3)), secondary_y=False)
    fig.update_yaxes(title_text="Litres collected", secondary_y=False)
    fig.update_yaxes(title_text="Wedding intensity", range=[0, 1.05], secondary_y=True, showgrid=False)
    fig.update_layout(bargap=0, hovermode="x unified", height=430, legend=dict(orientation="h", y=1.1))
    return fig, daily


def season_comparison(d):
    """Average litres per day in wedding season vs off-season."""
    per_day = d.groupby(["Season_Type", "Season_Period", "Date"]).Quantity_L.sum().reset_index()
    summary = (per_day.groupby("Season_Type").Quantity_L.agg(Avg_Litres_per_Day="mean", Days="count")
               .round(0).reset_index().sort_values("Avg_Litres_per_Day", ascending=False))
    base = summary.Avg_Litres_per_Day.max()
    summary["vs_Best_%"] = ((summary.Avg_Litres_per_Day / base - 1) * 100).round(1)
    fig1 = px.bar(summary, x="Season_Type", y="Avg_Litres_per_Day", color="Season_Type", text="Avg_Litres_per_Day",
                  color_discrete_map=SEASON_COLORS, title="Average litres collected per day")
    fig1.update_layout(showlegend=False, height=400)
    fig2 = px.box(per_day, x="Season_Period", y="Quantity_L", color="Season_Type",
                  color_discrete_map=SEASON_COLORS, title="Daily litres by season period",
                  labels={"Quantity_L": "Litres per day"})
    fig2.update_layout(height=400, xaxis_tickangle=-30)
    return fig1, fig2, summary


def monthly_heatmap(d, normalise=True):
    """Village × month heatmap of litres (normalised = each village relative to its own average)."""
    p = d.pivot_table(index="Village", columns="Year_Month", values="Quantity_L", aggfunc="sum")
    if normalise:
        p = p.div(p.mean(axis=1), axis=0).round(2)
    fig = px.imshow(p, aspect="auto", color_continuous_scale="RdYlGn",
                    labels=dict(color="× village avg" if normalise else "Litres"),
                    title="Monthly milk supply by village")
    fig.update_layout(height=560)
    return fig, p


def shift_analysis(d):
    """Morning vs evening: share of litres per village and fat/SNF by shift."""
    p = d.pivot_table(index="Village", columns="Shift", values="Quantity_L", aggfunc="sum")
    p = p.reindex(columns=["Morning", "Evening"]).fillna(0)
    p["Morning_Share"] = (p.Morning / (p.Morning + p.Evening)).round(3)
    p["Pattern"] = np.select([p.Morning_Share > 0.57, p.Morning_Share < 0.47],
                             ["Morning-heavy", "Evening-heavy"], "Balanced")
    p = p.sort_values("Morning_Share").reset_index()
    fig1 = px.bar(p, y="Village", x="Morning_Share", color="Pattern", orientation="h",
                  color_discrete_map={"Morning-heavy": "#1f4e79", "Balanced": "#9aa5b1", "Evening-heavy": "#e07b39"},
                  title="Share of milk poured in the morning shift")
    fig1.add_vline(x=0.5, line_dash="dash")
    fig1.update_layout(height=560, xaxis_tickformat=".0%")
    q = d.groupby(["Milk_Type", "Shift"])[["Fat_Pct", "SNF_Pct", "Quantity_L"]].mean().round(2).reset_index()
    fig2 = px.bar(q, x="Milk_Type", y="Fat_Pct", color="Shift", barmode="group", text="Fat_Pct",
                  color_discrete_sequence=["#1f4e79", "#e07b39"], title="Average fat % — morning vs evening")
    fig2.update_layout(height=400)
    return fig1, fig2, p, q


def wedding_sensitivity(d):
    """How much each village's supply drops in wedding season vs off-season."""
    per = (d.groupby(["Village", "Season_Type", "Date"]).Quantity_L.sum()
           .groupby(["Village", "Season_Type"]).mean().unstack())
    if not {"Wedding Season", "Off-Season"}.issubset(per.columns):
        return None, per
    per["Drop_%"] = ((1 - per["Wedding Season"] / per["Off-Season"]) * 100).round(1)
    per = per.sort_values("Drop_%").reset_index()
    fig = px.bar(per, x="Drop_%", y="Village", orientation="h", color="Drop_%",
                 color_continuous_scale="Oranges", title="Supply drop in wedding season vs off-season (%)")
    fig.update_layout(height=560)
    return fig, per


# ============================================================================================
# MEMBER 3 — EDA TECHNIQUES: DISTRIBUTIONS, CORRELATION, SUPPLIERS, ANOMALIES
# ============================================================================================
def distributions(d, var="Fat_Pct", by="Milk_Type"):
    """Histogram + box plot of a quality variable."""
    s = d.sample(min(len(d), 6000), random_state=1)
    fig1 = px.histogram(s, x=var, color=by, nbins=60, barmode="overlay", opacity=0.65, marginal="box",
                        color_discrete_sequence=PALETTE, title=f"Distribution of {var}")
    fig1.update_layout(height=430)
    order = d.groupby("Village")[var].median().sort_values().index.tolist()
    fig2 = px.box(s, x="Village", y=var, color=by, category_orders={"Village": order},
                  color_discrete_sequence=PALETTE, title=f"{var} by village (sorted by median)")
    fig2.update_layout(height=430, xaxis_tickangle=-40)
    stats = d.groupby(by)[var].describe().round(2)
    return fig1, fig2, stats


def correlation(d):
    """Correlation matrix of numeric measures + fat vs rate scatter."""
    acc = d[d.Status == "Accepted"]
    cols = [c for c in ["Quantity_L", "Fat_Pct", "SNF_Pct", "Added_Water_Pct", "Total_Solids_Pct",
                        "Rate_per_L", "Amount_Rs", "Wedding_Intensity"] if c in acc and acc[c].notna().any()]
    corr = acc[cols].corr().round(2)
    fig1 = px.imshow(corr, text_auto=True, color_continuous_scale="RdBu_r", zmin=-1, zmax=1,
                     title="Correlation matrix (accepted milk)")
    fig1.update_layout(height=520)
    s = acc.sample(min(len(acc), 3000), random_state=2)
    fig2 = px.scatter(s, x="Fat_Pct", y="Rate_per_L", color="Dairy_Union", symbol="Milk_Type", opacity=0.55,
                      color_discrete_sequence=PALETTE, title="Rate per litre rises with fat % (two-axis pricing)",
                      hover_data=["Village", "Farmer_ID", "SNF_Pct"])
    fig2.update_layout(height=520)
    return fig1, fig2, corr


def village_volume_price(d):
    """The key insight: villages that pour the most litres are not paid the most per litre."""
    n_days = d.Date.nunique()
    acc = d[d.Status == "Accepted"]
    v = d.groupby("Village").agg(Litres_per_Day=("Quantity_L", lambda s: s.sum() / n_days),
                                 Avg_Fat=("Fat_Pct", "mean"), Avg_SNF=("SNF_Pct", "mean"),
                                 Avg_Water=("Added_Water_Pct", "mean"),
                                 Rejected_pct=("Status", lambda s: (s == "Rejected").mean() * 100))
    v["Avg_Rate"] = acc.groupby("Village").Rate_per_L.mean()
    v = v.round(2).reset_index()
    v["Volume_Rank"] = v.Litres_per_Day.rank(ascending=False).astype(int)
    v["Rate_Rank"] = v.Avg_Rate.rank(ascending=False).astype(int)
    size = v.Avg_Water.fillna(1).clip(lower=0.5)
    fig = px.scatter(v, x="Litres_per_Day", y="Avg_Rate", size=size, color="Avg_Fat", text="Village",
                     color_continuous_scale="RdYlGn", size_max=45,
                     title="Volume vs price per litre (bubble size = added water %, colour = fat %)",
                     hover_data=["Avg_SNF", "Avg_Water", "Rejected_pct"])
    fig.update_traces(textposition="top center", textfont_size=10)
    fig.update_layout(height=560)
    return fig, v.sort_values("Litres_per_Day", ascending=False)


def supplier_analysis(d):
    """Farmer-level consistency and quality segments (pd.qcut), top & bottom suppliers."""
    acc = d[d.Status == "Accepted"]
    f = acc.groupby("Farmer_ID").agg(Village=("Village", "first"), Milk_Type=("Milk_Type", "first"),
                                     Total_Litres=("Quantity_L", "sum"), Records=("Quantity_L", "size"),
                                     Avg_Fat=("Fat_Pct", "mean"), Fat_SD=("Fat_Pct", "std"),
                                     Avg_SNF=("SNF_Pct", "mean"), Avg_Water=("Added_Water_Pct", "mean"),
                                     Avg_Rate=("Rate_per_L", "mean"), Earnings=("Amount_Rs", "sum"))
    f["Fat_CV_%"] = (f.Fat_SD / f.Avg_Fat * 100)
    f["Quality_Score"] = f.Avg_Fat + f.Avg_SNF
    seg = []
    for _, g in f.groupby("Milk_Type"):
        try:
            seg.append(pd.qcut(g.Quality_Score, 3, labels=["Low", "Medium", "High"]).astype(str))
        except ValueError:
            seg.append(pd.Series("Medium", index=g.index))
    f["Quality_Segment"] = pd.concat(seg)
    f = f.round(2).reset_index()
    fig1 = px.scatter(f, x="Avg_Fat", y="Fat_CV_%", size="Total_Litres", color="Quality_Segment",
                      symbol="Milk_Type", hover_data=["Farmer_ID", "Village", "Avg_Rate"],
                      color_discrete_map={"High": "#2e8b57", "Medium": "#c9a227", "Low": "#c0392b"},
                      title="Supplier consistency: average fat vs variability (lower CV = more consistent)")
    fig1.update_layout(height=500)
    top = f.nlargest(10, "Earnings")
    fig2 = px.bar(top.sort_values("Earnings"), x="Earnings", y="Farmer_ID", orientation="h", color="Avg_Rate",
                  color_continuous_scale="RdYlGn", hover_data=["Village", "Total_Litres"],
                  title="Top 10 suppliers by earnings (colour = avg ₹/L)")
    fig2.update_layout(height=420)
    seg_tab = pd.crosstab(f.Village, f.Quality_Segment).reindex(columns=["High", "Medium", "Low"], fill_value=0)
    fig3 = px.bar(seg_tab.reset_index(), x="Village", y=["High", "Medium", "Low"],
                  color_discrete_map={"High": "#2e8b57", "Medium": "#c9a227", "Low": "#c0392b"},
                  title="Quality segment of farmers in each village")
    fig3.update_layout(height=420, xaxis_tickangle=-40, legend_title="Segment")
    return fig1, fig2, fig3, f


def pricing_anomalies(d, threshold=3.0):
    """Fit Rate ~ Fat + SNF + SNF-penalty per dairy & month; large residuals = unusual payments."""
    acc = d[(d.Status == "Accepted") & d.Rate_per_L.notna()].copy()
    acc["Residual"] = np.nan
    for _, g in acc.groupby(["Dairy_Union", "Year_Month"]):
        if len(g) < 20:
            continue
        X = np.column_stack([g.Fat_Pct, g.SNF_Pct, np.clip(8 - g.SNF_Pct, 0, None), np.ones(len(g))])
        beta, *_ = np.linalg.lstsq(X, g.Rate_per_L.to_numpy(), rcond=None)
        acc.loc[g.index, "Residual"] = g.Rate_per_L - X @ beta
    acc["Flag"] = np.select([acc.Residual > threshold, acc.Residual < -threshold],
                            ["Overpaid", "Underpaid"], "Normal")
    by_farmer = (acc[acc.Flag != "Normal"].groupby(["Farmer_ID", "Village", "Flag"])
                 .agg(Flagged_Records=("Residual", "size"), Avg_Residual_Rs=("Residual", "mean"))
                 .round(2).reset_index().sort_values("Flagged_Records", ascending=False))
    r = acc.dropna(subset=["Residual"])
    s = r.sample(min(len(r), 6000), random_state=3)
    fig1 = px.histogram(s, x="Residual", nbins=120, color="Flag", log_y=True,
                        color_discrete_map={"Normal": "#9aa5b1", "Overpaid": "#c0392b", "Underpaid": "#1f4e79"},
                        title="Pricing residuals (₹/L above or below the expected rate)")
    fig1.update_layout(height=400)
    top = by_farmer.head(12)
    fig2 = px.bar(top, x="Flagged_Records", y="Farmer_ID", color="Flag", orientation="h",
                  hover_data=["Village", "Avg_Residual_Rs"],
                  color_discrete_map={"Overpaid": "#c0392b", "Underpaid": "#1f4e79"},
                  title="Farmers with most unusual payments")
    fig2.update_layout(height=420, yaxis={"categoryorder": "total ascending"})
    return fig1, fig2, by_farmer, acc


def adulteration_trend(d):
    """Share of records with > 5% added water, month by month, for each village."""
    t = (d.assign(Suspected=d.Added_Water_Pct > 5).groupby(["Year_Month", "Village"]).Suspected.mean()
         .mul(100).round(1).reset_index())
    worst = t.groupby("Village").Suspected.mean().nlargest(6).index
    fig = px.line(t[t.Village.isin(worst)], x="Year_Month", y="Suspected", color="Village", markers=True,
                  color_discrete_sequence=PALETTE, title="% of records with suspected watering (6 worst villages)",
                  labels={"Suspected": "% records with water > 5%"})
    fig.update_layout(height=430)
    return fig, t


# ============================================================================================
# MEMBER 4 — DASHBOARD & FINDINGS
# ============================================================================================
def kpis(d):
    """Headline numbers for the KPI cards."""
    acc = d[d.Status == "Accepted"]
    return {
        "Total litres": f"{d.Quantity_L.sum():,.0f}",
        "Farmers": f"{d.Farmer_ID.nunique():,}",
        "Avg fat %": f"{acc.Fat_Pct.mean():.2f}",
        "Avg SNF %": f"{acc.SNF_Pct.mean():.2f}",
        "Avg ₹ / litre": f"{acc.Rate_per_L.mean():.2f}",
        "Total payout ₹": f"{acc.Amount_Rs.sum() / 1e7:,.2f} Cr",
        "Rejected": f"{(d.Status == 'Rejected').mean() * 100:.1f}%",
    }


def price_per_kg_fat(d):
    """Dairies quote prices in ₹ per kg fat — step jumps show the price revisions."""
    acc = d[d.Status == "Accepted"]
    m = acc.groupby(["Year_Month", "Dairy_Union", "Milk_Type"]).agg(Amount=("Amount_Rs", "sum"),
                                                                    Fat_Kg=("Fat_Kg", "sum")).reset_index()
    m["Rs_per_Kg_Fat"] = (m.Amount / m.Fat_Kg).round(1)
    fig = px.line(m, x="Year_Month", y="Rs_per_Kg_Fat", color="Dairy_Union", line_dash="Milk_Type", markers=True,
                  color_discrete_sequence=PALETTE, title="Effective price paid per kg of fat (₹)")
    fig.update_layout(height=430)
    return fig, m


def dairy_share(d):
    """Share of litres by dairy union and season."""
    s = d.groupby(["Dairy_Union", "Season_Type"]).Quantity_L.sum().reset_index()
    fig = px.sunburst(s, path=["Dairy_Union", "Season_Type"], values="Quantity_L",
                      color="Dairy_Union", color_discrete_sequence=PALETTE, title="Litres by dairy and season")
    fig.update_layout(height=430)
    return fig, s


def key_findings(d):
    """Auto-generated findings from the current (filtered) data."""
    out = []
    _, _, sea = season_comparison(d)
    sea = sea.set_index("Season_Type")
    if {"Wedding Season", "Off-Season"}.issubset(sea.index):
        drop = (1 - sea.loc["Wedding Season", "Avg_Litres_per_Day"] / sea.loc["Off-Season", "Avg_Litres_per_Day"]) * 100
        out.append(f"Milk supply is **{drop:.0f}% lower in wedding season** than in the off-season "
                   f"({sea.loc['Wedding Season','Avg_Litres_per_Day']:,.0f} vs "
                   f"{sea.loc['Off-Season','Avg_Litres_per_Day']:,.0f} litres/day).")
    _, v = village_volume_price(d)
    if len(v) >= 3:
        top = v.iloc[0]
        out.append(f"**{top.Village}** supplies the most milk ({top.Litres_per_Day:,.0f} L/day) but ranks "
                   f"**#{top.Rate_Rank} of {len(v)}** on price per litre (avg water {top.Avg_Water:.1f}%).")
        best = v.sort_values("Avg_Rate", ascending=False).iloc[0]
        out.append(f"**{best.Village}** earns the best rate (₹{best.Avg_Rate:.2f}/L) with only "
                   f"{best.Litres_per_Day:,.0f} L/day — quality beats quantity.")
        corr = v[["Avg_Water", "Avg_Rate"]].corr().iloc[0, 1]
        if pd.notna(corr):
            out.append(f"Across villages, added water and rate per litre have correlation **{corr:.2f}**.")
    _, _, p, q = shift_analysis(d)
    out.append(f"{(p.Pattern == 'Morning-heavy').sum()} villages are morning-heavy, "
               f"{(p.Pattern == 'Evening-heavy').sum()} evening-heavy and {(p.Pattern == 'Balanced').sum()} balanced; "
               f"evening milk carries higher fat.")
    acc = d[d.Status == "Accepted"]
    mf = acc.groupby("Month").Fat_Pct.mean()
    if len(mf) > 6:
        out.append(f"Fat % peaks in month **{mf.idxmax()}** and is lowest in month **{mf.idxmin()}** (seasonal effect).")
    _, _, flagged, _ = pricing_anomalies(d)
    over = flagged[flagged.Flag == "Overpaid"].head(3)
    if len(over):
        out.append("Possible over-payments to review: " +
                   ", ".join(f"{r.Farmer_ID} ({r.Village}, {r.Flagged_Records} records)" for r in over.itertuples()) + ".")
    return out


# ============================================================================================
# MEMBER 1 — DATA ACQUISITION & CLEANING (extra helpers)
# ============================================================================================
def cleaning_summary(log):
    """Rows affected by each cleaning step (from data/cleaning_log.csv)."""
    log = log.copy()
    log["Rows_Removed"] = (log.Rows_Before - log.Rows_After).clip(lower=0)
    nums = log.Detail.astype(str).str.extract(r"([\d,]+)")[0].str.replace(",", "", regex=False)
    log["Values_Fixed"] = np.where(log.Rows_Removed > 0, 0, pd.to_numeric(nums, errors="coerce").fillna(0)).astype(int)
    work = log[(log.Rows_Removed > 0) | (log.Values_Fixed > 0)]
    work = work[~work.Action.str.startswith(("Load", "Save"))]
    long = work.melt(id_vars="Action", value_vars=["Rows_Removed", "Values_Fixed"], var_name="Type", value_name="Count")
    long = long[long.Count > 0]
    fig = px.bar(long, y="Action", x="Count", color="Type", orientation="h", log_x=True,
                 color_discrete_map={"Rows_Removed": "#c0392b", "Values_Fixed": "#2e8b57"},
                 title="What each cleaning step did (log scale)")
    fig.update_layout(height=520, yaxis={"categoryorder": "total ascending"})
    return fig, log[["Step", "Action", "Detail", "Rows_Before", "Rows_After"]]


def compare_raw_clean(raw, clean):
    """Side-by-side health check of the raw and the clean file."""
    def health(df):
        q = pd.to_numeric(df["Quantity_L"], errors="coerce")
        fat = pd.to_numeric(df["Fat_Pct"], errors="coerce")
        return {"Rows": len(df), "Duplicate rows": int(df.duplicated().sum()),
                "Missing cells": int(df.isna().sum().sum()),
                "Distinct Farmer_ID spellings": df.Farmer_ID.nunique(),
                "Distinct Village spellings": df.Village.nunique(),
                "Distinct Shift labels": df.Shift.nunique(),
                "Fat % > 15": int((fat > 15).sum()), "Quantity < 0 or ≥ 1000": int(((q < 0) | (q >= 1000)).sum()),
                "Max quantity (L)": round(float(q.max()), 1)}
    t = pd.DataFrame({"Raw file": health(raw), "Clean file": health(clean)})
    return t


# ============================================================================================
# GENERIC EDA — works for ANY CSV in the data folder
# ============================================================================================
def dataset_overview(df):
    """Column-by-column profile: type, missing values, unique values, example."""
    return pd.DataFrame({"Column": df.columns, "Type": df.dtypes.astype(str).values,
                         "Non_Null": df.notna().sum().values, "Missing": df.isna().sum().values,
                         "Missing_%": (df.isna().mean() * 100).round(2).values,
                         "Unique": df.nunique().values,
                         "Example": [str(df[c].dropna().iloc[0])[:30] if df[c].notna().any() else "" for c in df.columns]})


def numeric_summary(df):
    """df.describe() for numeric columns."""
    num = df.select_dtypes("number")
    return num.describe().T.round(2) if num.shape[1] else pd.DataFrame()


def missing_values(df):
    """Missing values per column."""
    m = df.isna().sum().rename("Missing").reset_index().rename(columns={"index": "Column"})
    fig = px.bar(m, x="Column", y="Missing", title="Missing values per column", color="Missing",
                 color_continuous_scale="Reds")
    fig.update_layout(height=380, xaxis_tickangle=-40)
    return fig, m


def numeric_histograms(df, max_cols=6):
    """Histogram of each numeric column."""
    cols = [c for c in df.select_dtypes("number").columns if df[c].nunique() > 1][:max_cols]
    if not cols:
        return None
    s = df.sample(min(len(df), 5000), random_state=1)
    n = len(cols); r = (n + 2) // 3
    fig = make_subplots(rows=r, cols=min(3, n), subplot_titles=cols)
    for i, c in enumerate(cols):
        fig.add_trace(go.Histogram(x=s[c], nbinsx=40, marker_color=PALETTE[i % len(PALETTE)], name=c),
                      row=i // 3 + 1, col=i % 3 + 1)
    fig.update_layout(height=300 * r, showlegend=False, title="Distribution of numeric columns")
    return fig


def categorical_counts(df, max_cols=4, top=15):
    """Most frequent values of text columns."""
    cols = [c for c in df.select_dtypes(exclude="number").columns if 1 < df[c].nunique() <= 200][:max_cols]
    if not cols:
        return None
    n = len(cols)
    fig = make_subplots(rows=(n + 1) // 2, cols=min(2, n), subplot_titles=cols)
    for i, c in enumerate(cols):
        vc = df[c].astype(str).value_counts().head(top)
        fig.add_trace(go.Bar(x=vc.index, y=vc.values, marker_color=PALETTE[i % len(PALETTE)], name=c),
                      row=i // 2 + 1, col=i % 2 + 1)
    fig.update_layout(height=340 * ((n + 1) // 2), showlegend=False, title="Most frequent values")
    return fig


def correlation_generic(df):
    """Correlation heatmap of numeric columns."""
    num = df.select_dtypes("number")
    num = num.loc[:, num.nunique() > 1]
    if num.shape[1] < 2:
        return None, pd.DataFrame()
    corr = num.corr().round(2)
    fig = px.imshow(corr, text_auto=True, color_continuous_scale="RdBu_r", zmin=-1, zmax=1, title="Correlation matrix")
    fig.update_layout(height=max(380, 45 * len(corr)))
    return fig, corr
