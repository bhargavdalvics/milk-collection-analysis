"""
build_website.py
----------------
Runs the whole Python analysis on EVERY CSV file inside ./data and saves the results
(charts, tables, printed output and the Python source code) into ./website/site_data.js.

Then just open  website/index.html  in any browser.

    python build_website.py

Add a new CSV to ./data, run this again, and it appears in the website's dataset menu.
"""
import os
import sys
import json
import time
import inspect
import shutil
import warnings
import pandas as pd
import plotly
import analysis as A

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
WEB = os.path.join(ROOT, "website")
os.makedirs(WEB, exist_ok=True)

# --------------------------------------------------------------------------------------------
# Team & project settings — edit names here (they can also be edited on the website itself)
# --------------------------------------------------------------------------------------------
PROJECT = {
    "title": "Milk Collection Quality and Pricing Analysis",
    "subtitle": "Exploring and visualizing dairy procurement data",
    "problem": "Every shift, collection centres record fat, SNF, quantity and rate for each farmer — but the records "
               "are used only for billing. Seasonal patterns, supplier consistency and the link between quality and "
               "price stay hidden.",
    "objectives": [
        ["Clean and explore", "Clean, preprocess and explore daily milk collection data."],
        ["Track quality", "Track quantity, fat and SNF across time and seasons (incl. wedding season)."],
        ["Compare shifts", "Compare morning and evening shift performance."],
        ["Identify suppliers", "Identify consistently high- and low-quality suppliers."],
        ["Relate price", "Relate rate per litre to fat and SNF; flag unusual payments."],
        ["Build the dashboard", "Present everything in an interactive dashboard for centre managers."],
    ],
}
TEAM = [
    {"name": "Ayush Kumar", "section": "m1", "presentation": "Presentation 1 + Week 5",
     "topic": "Introduction, Data Acquisition & Data Preparation",
     "rubric": "Selection of topic (5) · Data acquisition & preparation (10)",
     "notes": ["Introduce the team, the problem and why it matters to small dairy farmers.",
               "Explain where the data comes from and what each column means.",
               "Show the raw file's problems — duplicates, 3 date formats, ml vs litres, missing decimals.",
               "Walk through the cleaning log: every step, rows before and after.",
               "End with the clean file: ~210k records ready for analysis."]},
    {"name": "Member 2", "section": "m2", "presentation": "Presentation 2",
     "topic": "Exploratory Tools — Trends, Seasons & Shifts",
     "rubric": "Presentation on tools used (5)",
     "notes": ["Tools: pandas groupby / pivot_table / rolling, Plotly for interactive charts.",
               "Daily trend: supply falls sharply in wedding season and rises in the off-season (Chaturmas).",
               "Season comparison in numbers — litres per day by season type.",
               "Heatmap: which villages react most to the season.",
               "Shift analysis: morning-heavy vs evening-heavy villages; evening milk has more fat."]},
    {"name": "Member 3", "section": "m3", "presentation": "Presentation 3",
     "topic": "Techniques Applied on EDA — Quality, Price & Suppliers",
     "rubric": "Reporting the findings (10) — analysis part",
     "notes": ["Distributions of fat and SNF — cow vs buffalo, village by village.",
               "Correlation: rate rises with fat and SNF; added water pulls both down.",
               "Key insight: high-volume villages are NOT the best-paid — they add water.",
               "Supplier segmentation with pd.qcut and consistency (coefficient of variation).",
               "Regression residuals catch farmers who were paid more than the rate chart allows."]},
    {"name": "Member 4", "section": "m4", "presentation": "Presentation 4 + Final demo",
     "topic": "Visualization Tools, Dashboard & Findings",
     "rubric": "Reporting the findings (10) · Report (5) · Oral communication (5)",
     "notes": ["KPI cards give a manager the whole picture in one glance.",
               "Price per kg fat shows each dairy's price revisions as clear steps.",
               "Use the dairy filter and the chart builder live during the demo.",
               "Read out the auto-generated key findings.",
               "Close with recommendations: quality incentives, wedding-season retention, audit flagged payments."]},
]

TEMPLATE = None
CODE = {}


def fig_json(fig):
    """Plotly figure -> JSON (shared template stored once to keep the file small)."""
    global TEMPLATE
    if fig is None:
        return None
    fig.update_layout(margin=dict(l=60, r=30, t=70, b=60), title_x=0.01,
                      font=dict(family="Inter, Segoe UI, Roboto, sans-serif", size=12))
    j = json.loads(fig.to_json())
    t = j["layout"].pop("template", None)
    if TEMPLATE is None and t:
        TEMPLATE = t
    return {"data": j["data"], "layout": j["layout"]}


def table_json(df, max_rows=400):
    if df is None or len(df) == 0:
        return None
    df = df.copy()
    if not isinstance(df.index, pd.RangeIndex):
        df = df.reset_index()
    df.columns = [str(c) for c in df.columns]
    for c in df.columns:
        if pd.api.types.is_float_dtype(df[c]):
            df[c] = df[c].round(3)
    j = json.loads(df.head(max_rows).to_json(orient="split", date_format="iso", default_handler=str))
    return {"columns": j["columns"], "rows": j["data"], "total_rows": len(df)}


def printed(df, rows=25):
    """What Python would print in the terminal for this result."""
    if df is None or len(df) == 0:
        return "(empty result)"
    with pd.option_context("display.max_columns", 12, "display.width", 140, "display.max_colwidth", 40):
        return df.to_string(max_rows=rows) if len(df) > rows else df.to_string()


def item(id, title, func, call, figs=(), table=None, text=None, insight="", wide=False):
    CODE[func.__name__] = inspect.getsource(func)
    return {"id": id, "title": title, "func": func.__name__, "call": call, "insight": insight, "wide": wide,
            "figs": [f for f in (fig_json(x) for x in figs) if f], "table": table_json(table),
            "output": text if text is not None else printed(table)}


# --------------------------------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------------------------------
def milk_view(d):
    """All member 2-4 analyses for one (filtered) slice of milk data."""
    v = {"m2": [], "m3": [], "m4": []}
    f, daily = A.daily_trend(d)
    v["m2"].append(item("trend", "Daily milk collection vs wedding season", A.daily_trend,
                        "fig, daily = daily_trend(df)", [f], daily,
                        insight="Orange bands = wedding season intensity. Watch the blue line dip inside each band "
                                "and climb in the Chaturmas off-season (Jul–Oct).", wide=True))
    f1, f2, s = A.season_comparison(d)
    v["m2"].append(item("season", "Wedding season vs off-season", A.season_comparison,
                        "fig1, fig2, summary = season_comparison(df)\nprint(summary)", [f1, f2], s,
                        insight="Average litres collected per day in each season type.", wide=True))
    f, p = A.monthly_heatmap(d)
    v["m2"].append(item("heatmap", "Monthly supply heatmap by village", A.monthly_heatmap,
                        "fig, pivot = monthly_heatmap(df, normalise=True)\nprint(pivot)", [f], p,
                        insight="Each row is a village compared with its own average: green = above, red = below.",
                        wide=True))
    f1, f2, p, q = A.shift_analysis(d)
    v["m2"].append(item("shift", "Morning vs evening shift", A.shift_analysis,
                        "fig1, fig2, by_village, by_type = shift_analysis(df)\nprint(by_village)", [f1, f2], p,
                        insight="Some villages pour most milk in the morning, others in the evening.", wide=True))
    f, per = A.wedding_sensitivity(d)
    if f is not None:
        v["m2"].append(item("wedsens", "Which villages lose most milk in wedding season?", A.wedding_sensitivity,
                            "fig, table = wedding_sensitivity(df)\nprint(table)", [f], per,
                            insight="Villages near towns divert more milk to weddings, caterers and sweet shops."))

    f1, f2, st_ = A.distributions(d, "Fat_Pct", "Milk_Type")
    v["m3"].append(item("dist_fat", "Fat % distribution", A.distributions,
                        "fig1, fig2, stats = distributions(df, 'Fat_Pct', 'Milk_Type')\nprint(stats)", [f1, f2], st_,
                        insight="Buffalo milk carries ~6–7% fat, cow milk ~4%. Villages differ clearly.", wide=True))
    f1, f2, st_ = A.distributions(d, "SNF_Pct", "Milk_Type")
    v["m3"].append(item("dist_snf", "SNF % distribution", A.distributions,
                        "fig1, fig2, stats = distributions(df, 'SNF_Pct', 'Milk_Type')\nprint(stats)", [f1, f2], st_,
                        insight="SNF below 8.0% triggers a price deduction — watered milk sits on the left tail.",
                        wide=True))
    f1, f2, c = A.correlation(d)
    v["m3"].append(item("corr", "Correlation between quality and price", A.correlation,
                        "fig1, fig2, corr = correlation(df)\nprint(corr)", [f1, f2], c,
                        insight="Rate is driven by fat and SNF; added water pulls both down.", wide=True))
    f, vv = A.village_volume_price(d)
    v["m3"].append(item("volprice", "More milk ≠ more money: volume vs price", A.village_volume_price,
                        "fig, villages = village_volume_price(df)\nprint(villages)", [f], vv,
                        insight="Big red bubbles on the right = high volume, heavy watering, low rate.", wide=True))
    f1, f2, f3, fr = A.supplier_analysis(d)
    v["m3"].append(item("suppliers", "Supplier consistency & quality segments", A.supplier_analysis,
                        "fig1, fig2, fig3, farmers = supplier_analysis(df)\n"
                        "print(farmers.nlargest(10, 'Earnings'))", [f1, f2, f3],
                        fr.sort_values("Earnings", ascending=False),
                        insight="Segments use pd.qcut on fat + SNF within each milk type.", wide=True))
    f1, f2, fl, _ = A.pricing_anomalies(d)
    v["m3"].append(item("anomaly", "Unusual payments (regression residuals)", A.pricing_anomalies,
                        "fig1, fig2, flagged, detail = pricing_anomalies(df, threshold=3.0)\nprint(flagged.head(15))",
                        [f1, f2], fl, insight="Payments more than ₹3/L above or below the expected rate.", wide=True))
    f, t = A.adulteration_trend(d)
    v["m3"].append(item("water", "Suspected watering over time", A.adulteration_trend,
                        "fig, trend = adulteration_trend(df)\nprint(trend)", [f], t,
                        insight="Watering rises during wedding season in low-quality villages."))

    k = A.kpis(d)
    CODE["kpis"] = inspect.getsource(A.kpis)
    v["kpis"] = k
    findings = A.key_findings(d)
    v["m4"].append({**item("findings", "Key findings (auto-generated from the data)", A.key_findings,
                           "for line in key_findings(df):\n    print('•', line)", [], None,
                           text="\n".join("• " + x.replace("**", "") for x in findings), wide=True), "findings": findings})
    f, m = A.price_per_kg_fat(d)
    v["m4"].append(item("pkf", "Price paid per kg of fat — price revisions", A.price_per_kg_fat,
                        "fig, monthly = price_per_kg_fat(df)\nprint(monthly)", [f], m,
                        insight="Step jumps = announced price hikes; small bumps in wedding months = retention "
                                "incentives.", wide=True))
    f, s = A.dairy_share(d)
    v["m4"].append(item("share", "Litres by dairy and season", A.dairy_share,
                        "fig, share = dairy_share(df)\nprint(share)", [f], s, insight="Click a dairy to zoom in."))
    f, daily = A.daily_trend(d)
    v["m4"].append(item("trend4", "Collection trend", A.daily_trend, "fig, daily = daily_trend(df)", [f], daily))
    return v


def generic_section(df):
    out = []
    ov = A.dataset_overview(df)
    out.append(item("overview", "Column profile", A.dataset_overview, "profile = dataset_overview(df)\nprint(profile)",
                    [], ov, wide=True))
    ns = A.numeric_summary(df)
    if len(ns):
        out.append(item("describe", "Numeric summary (describe)", A.numeric_summary,
                        "print(numeric_summary(df))", [], ns, wide=True))
    if df.isna().any().any():
        f, m = A.missing_values(df)
        out.append(item("missing", "Missing values", A.missing_values, "fig, missing = missing_values(df)", [f], m))
    h = A.numeric_histograms(df)
    if h is not None:
        out.append(item("hist", "Numeric distributions", A.numeric_histograms, "fig = numeric_histograms(df)", [h],
                        None, text="(chart only)", wide=True))
    c = A.categorical_counts(df)
    if c is not None:
        out.append(item("cats", "Text columns — most frequent values", A.categorical_counts,
                        "fig = categorical_counts(df)", [c], None, text="(chart only)", wide=True))
    f, corr = A.correlation_generic(df)
    if f is not None:
        out.append(item("gcorr", "Correlation matrix", A.correlation_generic, "fig, corr = correlation_generic(df)",
                        [f], corr, wide=True))
    return out


def sample_rows(df, n=2500):
    s = df.sample(min(len(df), n), random_state=7).sort_index().reset_index(drop=True) if len(df) > n else df
    return table_json(s, max_rows=n)


# --------------------------------------------------------------------------------------------
def main():
    t0 = time.time()
    log = []
    def say(msg):
        print(msg); log.append(msg)

    files = sorted(f for f in os.listdir(DATA) if f.lower().endswith(".csv"))
    say(f"Found {len(files)} CSV files in data/: {', '.join(files)}")
    calendar = pd.read_csv(os.path.join(DATA, "season_calendar.csv")) if "season_calendar.csv" in files else None
    inv = A.file_inventory(DATA)
    raw_path = os.path.join(DATA, "milk_collection_raw.csv")
    raw_str = pd.read_csv(raw_path, dtype=str) if os.path.exists(raw_path) else None
    clean_path = os.path.join(DATA, "milk_collection_clean.csv")
    clean_str = pd.read_csv(clean_path, dtype=str) if os.path.exists(clean_path) else None
    log_path = os.path.join(DATA, "cleaning_log.csv")

    # Member 1 content is the same for every milk dataset
    m1 = [item("inventory", "Datasets available in the data folder", A.file_inventory,
               "inventory = file_inventory('data')\nprint(inventory)", [], inv,
               insight="Every CSV the build script found. Add a file and rebuild to analyse it.", wide=True)]
    if raw_str is not None:
        rep, miss = A.raw_quality_report(raw_str)
        f = A.px.bar(rep.sort_values("Rows"), x="Rows", y="Issue", orientation="h", log_x=True,
                     color_discrete_sequence=["#c0392b"], title="Problems found in the raw file (log scale)")
        f.update_layout(height=520)
        m1.append(item("rawq", "Data-quality problems in the raw file", A.raw_quality_report,
                       "raw = pd.read_csv('data/milk_collection_raw.csv', dtype=str)\n"
                       "issues, missing = raw_quality_report(raw)\nprint(issues)", [f], rep,
                       insight="These are the issues the cleaning script must fix.", wide=True))
        fm = A.px.bar(miss, x="Column", y="Missing", color_discrete_sequence=["#e07b39"],
                      title="Missing values per column (raw file)")
        m1.append(item("rawmiss", "Missing values in the raw file", A.raw_quality_report,
                       "issues, missing = raw_quality_report(raw)\nprint(missing)", [fm], miss))
        sh = raw_str.Shift.fillna("(blank)").value_counts().reset_index()
        sh.columns = ["Shift label in raw file", "Rows"]
        fs = A.px.bar(sh, x="Shift label in raw file", y="Rows", log_y=True, color_discrete_sequence=["#7d5ba6"],
                      title="Same thing, many spellings: Shift column in the raw file")
        CODE["value_counts"] = "raw['Shift'].value_counts(dropna=False)"
        m1.append({**item("shiftlabels", "Inconsistent labels", A.raw_quality_report,
                          "print(raw['Shift'].value_counts(dropna=False))", [fs], sh), "func": "value_counts"})
    if os.path.exists(log_path):
        f, lg = A.cleaning_summary(pd.read_csv(log_path))
        m1.append(item("cleanlog", "Cleaning pipeline — step by step", A.cleaning_summary,
                       "# python clean_data.py  -> writes data/cleaning_log.csv\n"
                       "fig, log = cleaning_summary(pd.read_csv('data/cleaning_log.csv'))\nprint(log)", [f], lg,
                       insight="Green = values corrected, red = rows removed.", wide=True))
    if raw_str is not None and clean_str is not None:
        cmp_ = A.compare_raw_clean(raw_str, clean_str)
        m1.append(item("compare", "Raw vs clean — before and after", A.compare_raw_clean,
                       "print(compare_raw_clean(raw, clean))", [], cmp_))

    site = {"project": PROJECT, "team": TEAM, "datasets": {}, "order": []}
    for fname in files:
        t1 = time.time()
        df = pd.read_csv(os.path.join(DATA, fname), low_memory=False)
        entry = {"file": fname, "rows": len(df), "cols": df.shape[1], "columns": list(map(str, df.columns)),
                 "sample": sample_rows(df), "kind": "generic"}
        if A.is_milk_dataset(df):
            d = A.prepare_milk(df, calendar)
            CODE["prepare_milk"] = inspect.getsource(A.prepare_milk)
            entry["kind"] = "milk"
            entry["is_raw"] = "raw" in fname.lower()
            entry["m1"] = m1
            entry["views"] = {"All dairies": milk_view(d)}
            if not entry["is_raw"]:
                for u in sorted(d.Dairy_Union.dropna().unique()):
                    if u != "All":
                        entry["views"][u] = milk_view(d[d.Dairy_Union == u])
            entry["generic"] = generic_section(df.sample(min(len(df), 50000), random_state=1))
            entry["date_range"] = f"{d.Date.min():%d %b %Y} – {d.Date.max():%d %b %Y}"
            entry["farmers"] = int(d.Farmer_ID.nunique())
            entry["villages"] = int(d.Village.nunique())
        else:
            entry["generic"] = generic_section(df)
        site["datasets"][fname] = entry
        site["order"].append(fname)
        say(f"  ✔ {fname:<32} {len(df):>8,} rows  [{entry['kind']}]  {time.time() - t1:5.1f}s")

    # default dataset first
    if "milk_collection_clean.csv" in site["order"]:
        site["order"].remove("milk_collection_clean.csv"); site["order"].insert(0, "milk_collection_clean.csv")
    site["template"] = TEMPLATE
    site["code"] = CODE
    site["built"] = time.strftime("%d %b %Y, %H:%M")
    say(f"Finished in {time.time() - t0:.1f}s")
    site["build_log"] = log

    with open(os.path.join(WEB, "site_data.js"), "w", encoding="utf-8") as fh:
        fh.write("window.SITE = ")
        json.dump(site, fh, separators=(",", ":"), ensure_ascii=False)
        fh.write(";")
    js = os.path.join(os.path.dirname(plotly.__file__), "package_data", "plotly.min.js")
    shutil.copy(js, os.path.join(WEB, "plotly.min.js"))
    mb = os.path.getsize(os.path.join(WEB, "site_data.js")) / 1e6
    print(f"\nWebsite data written: website/site_data.js ({mb:.1f} MB)")
    print("Open website/index.html in your browser.")


if __name__ == "__main__":
    sys.exit(main())
