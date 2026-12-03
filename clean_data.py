"""
clean_data.py
Turns data/milk_collection_raw.csv into data/milk_collection_clean.csv.
Every step is logged with before/after counts -> data/cleaning_log.csv  (use it on your slides!)

Run:  python clean_data.py
"""
import os
import re
import numpy as np
import pandas as pd

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
df = pd.read_csv(os.path.join(BASE, "milk_collection_raw.csv"), dtype=str)
villages = pd.read_csv(os.path.join(BASE, "villages_master.csv"))
calendar = pd.read_csv(os.path.join(BASE, "season_calendar.csv"), parse_dates=["Date"])

log = []
def step(name, detail, before, after):
    log.append(dict(Step=len(log) + 1, Action=name, Detail=detail, Rows_Before=before, Rows_After=after,
                    Rows_Affected=before - after if before != after else None))
    print(f"{len(log):>2}. {name:<38} {before:>8,} -> {after:>8,}   {detail}")

n0 = len(df)
step("Load raw file", f"{df.shape[1]} columns", n0, n0)

# 1. exact duplicates ---------------------------------------------------------------
b = len(df); df = df.drop_duplicates(); step("Drop exact duplicate rows", "double-uploaded shift files", b, len(df))

# 2. test rows ----------------------------------------------------------------------
b = len(df); df = df[~df.Farmer_ID.str.upper().eq("TEST")]; step("Remove test entries", "Farmer_ID = TEST", b, len(df))

# 3. standardise Farmer_ID: 'F-0012', 'f0012', '12' -> 'F0012' ------------------------
def fix_id(x):
    if pd.isna(x): return np.nan
    d = re.sub(r"\D", "", x)
    return f"F{int(d):04d}" if d else np.nan
bad = (~df.Farmer_ID.str.fullmatch(r"F\d{4}", na=False)).sum()
df["Farmer_ID"] = df.Farmer_ID.map(fix_id)
step("Standardise Farmer_ID format", f"{bad:,} IDs reformatted", len(df), len(df))

# 4. parse mixed date formats (YYYY-MM-DD, DD-MM-YYYY, DD/MM/YYYY) -------------------
iso = pd.to_datetime(df.Date, format="%Y-%m-%d", errors="coerce")
dmy = pd.to_datetime(df.Date, format="%d-%m-%Y", errors="coerce")
dms = pd.to_datetime(df.Date, format="%d/%m/%Y", errors="coerce")
nonstd = iso.isna().sum()
df["Date"] = iso.fillna(dmy).fillna(dms)
step("Parse mixed date formats", f"{nonstd:,} non-ISO dates converted", len(df), len(df))
b = len(df)
df = df[df.Date.between("2025-04-01", "2026-10-31")]
step("Drop invalid / out-of-range dates", "e.g. year typed as 2062", b, len(df))

# 5. categorical spellings ------------------------------------------------------------
shift_map = {"morning": "Morning", "m": "Morning", "morn": "Morning",
             "evening": "Evening", "e": "Evening", "eve": "Evening"}
bad = (~df.Shift.isin(["Morning", "Evening"])).sum()
df["Shift"] = df.Shift.str.strip().str.lower().map(shift_map)
step("Standardise Shift labels", f"{bad:,} values fixed (M, Morn, EVENING...)", len(df), len(df))

type_map = {"cow": "Cow", "c": "Cow", "buffalo": "Buffalo", "buff": "Buffalo", "b": "Buffalo"}
bad = (~df.Milk_Type.isin(["Cow", "Buffalo"])).sum()
df["Milk_Type"] = df.Milk_Type.str.strip().str.lower().map(type_map)
step("Standardise Milk_Type labels", f"{bad:,} values fixed", len(df), len(df))

# 6. Village: trust Centre_Code (machine generated) over typed village names ---------------
bad = (~df.Village.isin(villages.Village)).sum()
df["Village"] = df.Centre_Code.map(villages.set_index("Centre_Code").Village)
step("Fix Village names via Centre_Code", f"{bad:,} typos / blanks / case issues", len(df), len(df))

# 7. fill missing Shift / Milk_Type from farmer's own history ---------------------------
mt = df.dropna(subset=["Milk_Type"]).groupby("Farmer_ID").Milk_Type.agg(lambda s: s.mode()[0])
miss = df.Milk_Type.isna().sum()
df["Milk_Type"] = df.Milk_Type.fillna(df.Farmer_ID.map(mt))
step("Impute Milk_Type from farmer profile", f"{miss:,} filled", len(df), len(df))
b = len(df); df = df.dropna(subset=["Shift"]); step("Drop rows with unknown Shift", "cannot be inferred", b, len(df))

# 8. numeric conversion ---------------------------------------------------------------
txt = df.Rate_per_L.str.contains("Rs", na=False).sum()
df["Rate_per_L"] = df.Rate_per_L.str.replace("Rs", "", regex=False).str.strip()
for c in ["Quantity_L", "Fat_Pct", "SNF_Pct", "Added_Water_Pct", "Rate_per_L", "Amount_Rs"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
step("Convert text to numbers", f"{txt:,} rates stored as 'Rs xx.xx'", len(df), len(df))

# 9. unit / decimal errors -----------------------------------------------------------
m = df.Fat_Pct > 15; k1 = m.sum(); df.loc[m, "Fat_Pct"] /= 10
m = df.SNF_Pct > 15; k2 = m.sum(); df.loc[m, "SNF_Pct"] /= 10
step("Fix missing decimal in Fat/SNF", f"{k1} fat + {k2} SNF values divided by 10", len(df), len(df))
m = df.Quantity_L >= 1000; k = m.sum(); df.loc[m, "Quantity_L"] /= 1000
step("Fix quantity entered in ml", f"{k} values divided by 1000", len(df), len(df))
m = df.Quantity_L < 0; k = m.sum(); df.loc[m, "Quantity_L"] = df.loc[m, "Quantity_L"].abs()
step("Fix negative quantity (sign error)", f"{k} values", len(df), len(df))
m = (df.Fat_Pct == 0) | (df.SNF_Pct == 0); k = m.sum()
df.loc[m, ["Fat_Pct", "SNF_Pct"]] = np.nan
step("Analyser glitch (0% fat/SNF) -> missing", f"{k} rows", len(df), len(df))

# 10. outliers on quantity: farmer-level robust z-score ---------------------------------
med = df.groupby(["Farmer_ID", "Shift"]).Quantity_L.transform("median")
mad = df.groupby(["Farmer_ID", "Shift"]).Quantity_L.transform(lambda s: (s - s.median()).abs().median()) + 0.1
rz = 0.6745 * (df.Quantity_L - med) / mad
b = len(df); df = df[~(rz.abs() > 15)]
step("Remove extreme quantity outliers", "robust z > 15 vs farmer's own median", b, len(df))

# 11. missing values -----------------------------------------------------------------
b = len(df); df = df.dropna(subset=["Quantity_L"]); step("Drop rows with missing Quantity", "no basis for imputation", b, len(df))
miss = df[["Fat_Pct", "SNF_Pct"]].isna().any(axis=1).sum()
b = len(df); df = df.dropna(subset=["Fat_Pct", "SNF_Pct"])
step("Drop rows with missing Fat/SNF", "quality unknown -> rate unverifiable", b, len(df))
miss = df.Added_Water_Pct.isna().sum()
df["Added_Water_Pct"] = df.Added_Water_Pct.fillna(
    df.groupby(["Farmer_ID", df.Date.dt.to_period("M")]).Added_Water_Pct.transform("median"))
step("Impute Added_Water_Pct", f"{miss:,} filled with farmer's monthly median", len(df), len(df))
miss = df.Rate_per_L.isna().sum()
accepted = df.Status.eq("Accepted")
df.loc[df.Rate_per_L.isna() & accepted, "Rate_per_L"] = (df.Amount_Rs / df.Quantity_L).round(2)
df.loc[df.Rate_per_L.isna() & ~accepted, "Rate_per_L"] = 0.0
step("Recover missing Rate from Amount/Qty", f"{miss:,} filled", len(df), len(df))
df["Amount_Rs"] = (df.Quantity_L * df.Rate_per_L).round(2)       # recompute after fixes

# 12. range validation -------------------------------------------------------------------
ok = df.Fat_Pct.between(2.0, 10.0) & df.SNF_Pct.between(6.0, 10.5) & df.Quantity_L.between(0.1, 150)
b = len(df); df = df[ok]; step("Validate physical ranges", "Fat 2-10%, SNF 6-10.5%, Qty 0.1-150 L", b, len(df))

# 13. derived features ---------------------------------------------------------------------
df = df.merge(calendar[["Date", "Season_Period", "Wedding_Intensity", "Agri_Season", "Festival"]], on="Date", how="left")
df["Festival"] = df.Festival.fillna("No Festival")
df["Season_Type"] = np.select(
    [df.Season_Period.str.contains("Wedding Season"), df.Season_Period.str.contains("Off-Season")],
    ["Wedding Season", "Off-Season"], default="Other / Transition")
df["Year"] = df.Date.dt.year
df["Month"] = df.Date.dt.month
df["Month_Name"] = df.Date.dt.strftime("%b")
df["Year_Month"] = df.Date.dt.strftime("%Y-%m")
df["Weekday"] = df.Date.dt.day_name()
df["Total_Solids_Pct"] = (df.Fat_Pct + df.SNF_Pct).round(2)
df["Fat_Kg"] = (df.Quantity_L * 1.03 * df.Fat_Pct / 100).round(3)    # milk density ~1.03 kg/L
df["SNF_Kg"] = (df.Quantity_L * 1.03 * df.SNF_Pct / 100).round(3)
# quality grade relative to milk type (cow & buffalo differ naturally)
def grade(g):
    return pd.qcut(g.Total_Solids_Pct, 3, labels=["Low", "Medium", "High"])
df["Quality_Grade"] = df.groupby("Milk_Type", group_keys=False).apply(grade, include_groups=False).astype(str)
df["Adulteration_Flag"] = np.where(df.Added_Water_Pct > 5, "Suspected", "OK")

df = df.sort_values(["Date", "Shift", "Centre_Code", "Farmer_ID"], key=lambda s: s.map({"Morning": 0, "Evening": 1}) if s.name == "Shift" else s)
df["Date"] = df.Date.dt.date
df.to_csv(os.path.join(BASE, "milk_collection_clean.csv"), index=False)
step("Save clean file", f"{df.shape[1]} columns incl. derived features", len(df), len(df))
pd.DataFrame(log).to_csv(os.path.join(BASE, "cleaning_log.csv"), index=False)
print(f"\nKept {len(df):,} of {n0:,} rows ({len(df)/n0:.1%})")
