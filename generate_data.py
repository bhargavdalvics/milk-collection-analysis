"""
generate_data.py
Simulated milk-collection records for Indian dairy cooperatives.

Built-in behaviours (all documented in DATA_DICTIONARY.md):
  * Wedding season  -> farmers sell milk locally (caterers, sweet shops) -> less milk reaches the dairy
  * Off-season (Chaturmas, no weddings) + monsoon green fodder -> supply rises
  * Biological flush (Oct-Feb) and lean (Apr-Jun) seasons; fat higher in winter, lower in summer
  * Location-wise quality: each village has its own quality, water-adulteration level and trend
  * Shift pattern: some villages pour more milk in the morning, some in the evening, some balanced
  * High-volume / low-quality villages: watered milk inflates litres but lowers fat & SNF -> low rate
  * Two-axis pricing (fat + SNF) with dairy-specific multipliers and dated price revisions
  * Wedding-season retention incentive (two dairies) and a centre-level over-payment anomaly
  * Farmer churn (late joiners, early leavers), absent days, rejected milk

Run:  python generate_data.py         -> writes CSVs into ./data
"""
import os
import numpy as np
import pandas as pd

SEED = 2026
rng = np.random.default_rng(SEED)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
os.makedirs(OUT, exist_ok=True)

START, END = "2025-04-01", "2026-10-31"
DATES = pd.date_range(START, END, freq="D")
ND = len(DATES)

# --------------------------------------------------------------------------------------
# 1. Season calendar (approximate Hindu wedding-muhurat calendar)
# --------------------------------------------------------------------------------------
periods = [
    ("2025-04-01", "2025-04-13", "Kharmas (No Weddings)",       0.05),
    ("2025-04-14", "2025-06-08", "Wedding Season",              0.80),
    ("2025-06-09", "2025-07-05", "Light Wedding Period",        0.25),
    ("2025-07-06", "2025-11-01", "Off-Season (Chaturmas)",      0.00),
    ("2025-11-02", "2025-12-15", "Peak Wedding Season",         1.00),
    ("2025-12-16", "2026-01-14", "Kharmas (No Weddings)",       0.05),
    ("2026-01-15", "2026-02-23", "Wedding Season",              0.90),
    ("2026-02-24", "2026-03-03", "Holashtak (No Weddings)",     0.10),
    ("2026-03-04", "2026-03-14", "Wedding Season",              0.60),
    ("2026-03-15", "2026-04-13", "Kharmas (No Weddings)",       0.05),
    ("2026-04-14", "2026-05-16", "Wedding Season",              0.90),
    ("2026-05-17", "2026-06-15", "Adhik Maas (No Weddings)",    0.10),
    ("2026-06-16", "2026-07-24", "Light Wedding Period",        0.55),
    ("2026-07-25", "2026-10-31", "Off-Season (Chaturmas)",      0.00),
]
cal = pd.DataFrame({"Date": DATES})
cal["Season_Period"] = ""
cal["Wedding_Intensity"] = 0.0
for s, e, name, inten in periods:
    m = (cal.Date >= s) & (cal.Date <= e)
    cal.loc[m, "Season_Period"] = name
    cal.loc[m, "Wedding_Intensity"] = inten
# smooth transitions (weddings don't switch on overnight)
cal["Wedding_Intensity"] = cal["Wedding_Intensity"].rolling(7, center=True, min_periods=1).mean().round(3)
# Diwali 2025 (20 Oct): sweet-making demand pulls milk away for ~6 days
diwali = (cal.Date >= "2025-10-15") & (cal.Date <= "2025-10-21")
cal["Festival"] = np.where(diwali, "Diwali", "No Festival")
cal["Agri_Season"] = cal.Date.dt.month.map(
    {1: "Winter (Flush)", 2: "Winter (Flush)", 3: "Summer (Lean)", 4: "Summer (Lean)", 5: "Summer (Lean)",
     6: "Summer (Lean)", 7: "Monsoon", 8: "Monsoon", 9: "Monsoon", 10: "Post-Monsoon (Flush)",
     11: "Winter (Flush)", 12: "Winter (Flush)"})
W = cal["Wedding_Intensity"].to_numpy()
FEST = diwali.to_numpy()
MONTH = cal.Date.dt.month.to_numpy()

# biological yield factor by month (buffalo calve Jul-Dec -> stronger seasonality)
bio_cow = {1: 1.05, 2: 1.03, 3: 0.98, 4: 0.92, 5: 0.87, 6: 0.89, 7: 0.97, 8: 1.03, 9: 1.06, 10: 1.08, 11: 1.08, 12: 1.07}
bio_buf = {1: 1.08, 2: 1.04, 3: 0.95, 4: 0.88, 5: 0.82, 6: 0.85, 7: 0.95, 8: 1.04, 9: 1.09, 10: 1.12, 11: 1.12, 12: 1.10}
BIO_COW = np.array([bio_cow[m] for m in MONTH])
BIO_BUF = np.array([bio_buf[m] for m in MONTH])
# fat/SNF seasonal shift: winter up, summer down
fat_season = {1: .22, 2: .15, 3: 0, 4: -.15, 5: -.28, 6: -.25, 7: -.10, 8: -.05, 9: 0, 10: .08, 11: .18, 12: .24}
snf_season = {1: .08, 2: .06, 3: 0, 4: -.08, 5: -.15, 6: -.14, 7: -.10, 8: -.06, 9: -.02, 10: .02, 11: .05, 12: .08}
FAT_S = np.array([fat_season[m] for m in MONTH])
SNF_S = np.array([snf_season[m] for m in MONTH])

# --------------------------------------------------------------------------------------
# 2. Dairy unions and price revisions
# --------------------------------------------------------------------------------------
dairies = pd.DataFrame([
    # name,     state,         district,  price_mult, wedding incentive (Rs/L at full intensity)
    ("Amul",    "Gujarat",     "Anand",     1.04, 0.0),
    ("Sumul",   "Gujarat",     "Surat",     1.02, 1.0),
    ("Gokul",   "Maharashtra", "Kolhapur",  1.00, 1.5),
    ("Verka",   "Punjab",      "Ludhiana",  1.03, 0.0),
    ("Nandini", "Karnataka",   "Mandya",    0.95, 0.0),
], columns=["Dairy_Union", "State", "District", "Price_Multiplier", "Wedding_Incentive_Rs_per_L"])

revisions = pd.DataFrame([
    ("Amul",    "2025-05-01", 2.0), ("Amul",    "2026-06-01", 1.2),
    ("Sumul",   "2025-09-01", 1.5), ("Sumul",   "2026-03-02", 2.4),
    ("Gokul",   "2025-10-01", 1.5), ("Gokul",   "2026-07-01", 2.0),
    ("Verka",   "2025-07-21", 4.9), ("Verka",   "2026-05-01", 1.5),
    ("Nandini", "2025-08-01", 3.0), ("Nandini", "2026-04-01", 2.0),
], columns=["Dairy_Union", "Effective_Date", "Hike_Percent"])
revisions["Effective_Date"] = pd.to_datetime(revisions.Effective_Date)

# --------------------------------------------------------------------------------------
# 3. Villages (collection centres): every combination of behaviours is represented
#    vol: H/M/L   qual: H/M/L   shift: Morning/Balanced/Evening   wed: H/M/L sensitivity
#    trend: Improving/Stable/Declining   cow_share: share of farmers with cows
# --------------------------------------------------------------------------------------
V = [
    # dairy,   village,         vol, qual, shift,      wed, trend,       cow_share
    ("Amul",   "Boriavi",       "H", "L", "Morning",  "H", "Stable",    0.30),
    ("Amul",   "Karamsad",      "M", "H", "Balanced", "M", "Stable",    0.20),
    ("Amul",   "Vaso",          "L", "H", "Evening",  "L", "Improving", 0.10),
    ("Amul",   "Sojitra",       "H", "M", "Evening",  "M", "Declining", 0.40),
    ("Sumul",  "Bardoli",       "H", "M", "Morning",  "H", "Improving", 0.60),
    ("Sumul",  "Mandvi",        "M", "L", "Evening",  "L", "Declining", 0.70),
    ("Sumul",  "Kamrej",        "H", "L", "Balanced", "H", "Stable",    0.50),
    ("Sumul",  "Vyara",         "L", "M", "Morning",  "L", "Stable",    0.80),
    ("Gokul",  "Kagal",         "M", "H", "Morning",  "M", "Stable",    0.25),
    ("Gokul",  "Gadhinglaj",    "L", "M", "Evening",  "H", "Improving", 0.45),
    ("Gokul",  "Radhanagari",   "L", "H", "Balanced", "L", "Stable",    0.15),
    ("Gokul",  "Shirol",        "H", "L", "Morning",  "M", "Declining", 0.55),
    ("Verka",  "Jagraon",       "H", "H", "Morning",  "M", "Stable",    0.20),
    ("Verka",  "Raikot",        "M", "M", "Evening",  "H", "Stable",    0.35),
    ("Verka",  "Samrala",       "H", "L", "Evening",  "L", "Improving", 0.40),
    ("Verka",  "Khanna",        "L", "M", "Balanced", "H", "Declining", 0.30),
    ("Nandini","Maddur",        "H", "M", "Balanced", "M", "Stable",    0.90),
    ("Nandini","Malavalli",     "M", "L", "Morning",  "L", "Declining", 0.95),
    ("Nandini","Pandavapura",   "L", "H", "Evening",  "M", "Improving", 0.85),
    ("Nandini","Srirangapatna", "H", "L", "Morning",  "H", "Stable",    0.90),
]
villages = pd.DataFrame(V, columns=["Dairy_Union", "Village", "Volume_Level", "Quality_Level",
                                    "Shift_Pattern", "Wedding_Sensitivity", "Quality_Trend", "Cow_Share"])
villages.insert(0, "Centre_Code", [f"MCC{i+1:02d}" for i in range(len(villages))])
villages = villages.merge(dairies[["Dairy_Union", "State", "District"]], on="Dairy_Union")

VOL = {"H": 1.3, "M": 1.0, "L": 0.65}
WATER = {"H": 0.6, "M": 2.8, "L": 6.0}          # mean added water %
QOFF_FAT = {"H": 0.25, "M": 0.0, "L": -0.15}     # genuine quality offset (feed/breed)
QOFF_SNF = {"H": 0.12, "M": 0.0, "L": -0.08}
MSHARE = {"Morning": 0.63, "Balanced": 0.52, "Evening": 0.41}
WSENS = {"H": 0.32, "M": 0.18, "L": 0.06}
# water multiplier at start -> end of period
TREND = {"Improving": (1.35, 0.45), "Stable": (1.0, 1.0), "Declining": (0.65, 1.45)}

# --------------------------------------------------------------------------------------
# 4. Farmers
# --------------------------------------------------------------------------------------
FPV = 10
rows = []
fid = 0
for _, v in villages.iterrows():
    for k in range(FPV):
        fid += 1
        mtype = "Cow" if rng.random() < v.Cow_Share else "Buffalo"
        herd = int(np.clip(rng.gamma(2.2, 1.6), 1, 14))
        if v.Volume_Level == "H":
            herd = int(np.clip(herd + rng.integers(1, 4), 1, 18))
        join = pd.Timestamp(START)
        leave = pd.Timestamp(END)
        u = rng.random()
        if u < 0.06:
            join = pd.Timestamp(START) + pd.Timedelta(days=int(rng.integers(60, 400)))
        elif u < 0.10:
            leave = pd.Timestamp(START) + pd.Timedelta(days=int(rng.integers(200, 520)))
        rows.append(dict(
            Farmer_ID=f"F{fid:04d}", Centre_Code=v.Centre_Code, Village=v.Village, Dairy_Union=v.Dairy_Union,
            Milk_Type=mtype, Herd_Size=herd, Join_Date=join.date(), Exit_Date=leave.date(),
            # hidden behavioural traits (exported for teachers/validation only)
            _qual=rng.normal(0, 0.18), _consist=rng.choice([0.6, 1.0, 1.6], p=[.3, .5, .2]),
            _water_prop=rng.lognormal(0, 0.45), _absent=rng.uniform(0.01, 0.07),
            _wed_prop=rng.uniform(0.4, 1.6)))
farmers = pd.DataFrame(rows)

# --------------------------------------------------------------------------------------
# 5. Record generation (vectorised per farmer)
# --------------------------------------------------------------------------------------
vlook = villages.set_index("Centre_Code")
dlook = dairies.set_index("Dairy_Union")
t_frac = np.linspace(0, 1, ND)

# village-level daily weather/feed shock (AR(1))
vshock = {}
for c in villages.Centre_Code:
    e = rng.normal(0, 0.035, ND)
    s = np.zeros(ND)
    for i in range(1, ND):
        s[i] = 0.85 * s[i - 1] + e[i]
    vshock[c] = s

# price index per dairy per day
price_idx = {}
for d in dairies.Dairy_Union:
    idx = np.ones(ND)
    for _, r in revisions[revisions.Dairy_Union == d].iterrows():
        idx[cal.Date.to_numpy() >= np.datetime64(r.Effective_Date)] *= 1 + r.Hike_Percent / 100
    price_idx[d] = idx

FAVOURED = []  # centre operator over-payment anomaly
shirol = farmers[farmers.Village == "Shirol"].Farmer_ID.tolist()
FAVOURED = shirol[:3]
fav_window = ((cal.Date >= "2026-02-01") & (cal.Date <= "2026-04-30")).to_numpy()

recs = []
for _, f in farmers.iterrows():
    v = vlook.loc[f.Centre_Code]
    dmeta = dlook.loc[f.Dairy_Union]
    active = ((cal.Date >= pd.Timestamp(f.Join_Date)) & (cal.Date <= pd.Timestamp(f.Exit_Date))).to_numpy()
    cow = f.Milk_Type == "Cow"
    per_animal = 9.0 if cow else 6.8
    bio = BIO_COW if cow else BIO_BUF
    daily = f.Herd_Size * per_animal * 0.55 * VOL[v.Volume_Level]   # ~55% of animals in milk
    # supply factor: wedding diversion + Diwali + bio + monsoon fodder bonus
    wed_cut = WSENS[v.Wedding_Sensitivity] * W * f._wed_prop
    fodder = np.where(np.isin(MONTH, [7, 8, 9]), 1.04, 1.0)
    supply = daily * bio * fodder * (1 - np.clip(wed_cut, 0, 0.6)) * np.where(FEST, 0.88, 1.0) \
        * (1 + vshock[f.Centre_Code])
    w0, w1 = TREND[v.Quality_Trend]
    water_mean = WATER[v.Quality_Level] * (w0 + (w1 - w0) * t_frac) * f._water_prop
    if v.Quality_Level == "L":                 # demand pressure -> more watering in wedding season
        water_mean = water_mean + 1.5 * W
    ms = MSHARE[v.Shift_Pattern]
    base_fat = (4.05 if cow else 6.75) + QOFF_FAT[v.Quality_Level] + f._qual
    base_snf = (8.45 if cow else 8.95) + QOFF_SNF[v.Quality_Level] + f._qual * 0.35
    for shift, share, fat_add in (("Morning", ms, 0.0), ("Evening", 1 - ms, 0.28 if cow else 0.38)):
        n = ND
        present = active & (rng.random(n) > f._absent)
        qty_true = supply * share * rng.normal(1, 0.07 * f._consist, n)
        water = np.clip(rng.normal(water_mean, 1.2 + 0.8 * f._consist, n), 0, 30)
        qty = qty_true * (1 + water / 100)
        fat = (base_fat + fat_add + FAT_S * (1.3 if not cow else 1.0) + rng.normal(0, 0.14 * f._consist, n)) \
            * (1 - water / 100)
        snf = (base_snf + SNF_S + (0.04 if shift == "Evening" else 0) + rng.normal(0, 0.07 * f._consist, n)) \
            * (1 - water / 100)
        fat, snf = np.round(fat, 1), np.round(snf, 1)
        rate = (6.46 * fat + 1.69 * snf) * dmeta.Price_Multiplier * price_idx[f.Dairy_Union]
        rate -= np.where(snf < 8.0, (8.0 - snf) * 10, 0)                  # SNF deduction Rs1 per 0.1
        rate += dmeta.Wedding_Incentive_Rs_per_L * W                      # retention incentive
        status = np.where((water > 14) | (fat < 2.7) | (snf < 6.9), "Rejected", "Accepted")
        if f.Farmer_ID in FAVOURED and shift == "Evening":
            bump = fav_window & (rng.random(n) < 0.45)
            rate = rate + np.where(bump, rng.uniform(4, 7, n), 0)
        manual = rng.random(n) < 0.002                                    # manual overrides
        rate = rate + np.where(manual, rng.choice([-6, -4, 5, 8], n), 0)
        rate = np.round(np.maximum(rate, 0), 2)
        rate = np.where(status == "Rejected", 0.0, rate)
        qty = np.round(np.maximum(qty, 0.2), 1)
        amount = np.round(qty * rate, 2)
        df = pd.DataFrame(dict(Date=cal.Date.values, Shift=shift, Farmer_ID=f.Farmer_ID,
                               Milk_Type=f.Milk_Type, Quantity_L=qty, Fat_Pct=fat, SNF_Pct=snf,
                               Added_Water_Pct=np.round(water, 1), Rate_per_L=rate, Amount_Rs=amount,
                               Status=status))[present]
        df["Centre_Code"] = f.Centre_Code
        df["Village"] = f.Village
        df["Dairy_Union"] = f.Dairy_Union
        df["State"] = v.State
        df["District"] = v.District
        recs.append(df)

data = pd.concat(recs, ignore_index=True)
data["_so"] = data.Shift.map({"Morning": 0, "Evening": 1})
data = data.sort_values(["Date", "_so", "Centre_Code", "Farmer_ID"]).drop(columns="_so").reset_index(drop=True)
data.insert(0, "Record_ID", [f"R{i+1:07d}" for i in range(len(data))])
cols = ["Record_ID", "Date", "Shift", "Dairy_Union", "State", "District", "Centre_Code", "Village",
        "Farmer_ID", "Milk_Type", "Quantity_L", "Fat_Pct", "SNF_Pct", "Added_Water_Pct",
        "Rate_per_L", "Amount_Rs", "Status"]
data = data[cols]
truth = data.copy()

# --------------------------------------------------------------------------------------
# 6. Make the raw file messy (realistic data-entry & machine errors)
# --------------------------------------------------------------------------------------
raw = data.copy()
raw["Date"] = raw.Date.dt.strftime("%Y-%m-%d")
N = len(raw)
def pick(frac):
    return rng.choice(N, int(N * frac), replace=False)

for c in ["Quantity_L", "Fat_Pct", "SNF_Pct", "Rate_per_L", "Added_Water_Pct", "Amount_Rs"]:
    raw[c] = raw[c].astype(object)

# date format mix (day-first)
i = pick(0.10); raw.loc[i, "Date"] = data.loc[i, "Date"].dt.strftime("%d-%m-%Y")
i = pick(0.05); raw.loc[i, "Date"] = data.loc[i, "Date"].dt.strftime("%d/%m/%Y")
# shift spellings
for frac, m, e in [(0.04, "morning", "evening"), (0.03, "M", "E"), (0.02, "MORNING", "EVENING"), (0.02, "Morn", "Eve")]:
    i = pick(frac); raw.loc[i, "Shift"] = raw.loc[i, "Shift"].map({"Morning": m, "Evening": e}).fillna(raw.loc[i, "Shift"])
# milk type spellings
for frac, c_, b_ in [(0.03, "cow", "buffalo"), (0.02, "COW", "Buff"), (0.01, "C", "B")]:
    i = pick(frac); raw.loc[i, "Milk_Type"] = raw.loc[i, "Milk_Type"].map({"Cow": c_, "Buffalo": b_}).fillna(raw.loc[i, "Milk_Type"])
# village spelling / whitespace / case
typos = {"Boriavi": "Boriyavi", "Karamsad": "Karamsadh", "Gadhinglaj": "Gadhinglej", "Srirangapatna": "Srirangapattana",
         "Radhanagari": "Radhanagri", "Pandavapura": "Pandavpura", "Jagraon": "Jagrao", "Malavalli": "Malvalli"}
i = pick(0.02); raw.loc[i, "Village"] = raw.loc[i, "Village"].map(lambda s: typos.get(s, s.upper()))
i = pick(0.02); raw.loc[i, "Village"] = raw.loc[i, "Village"].map(lambda s: f"  {s.lower()} ")
# farmer id formats
i = pick(0.02); raw.loc[i, "Farmer_ID"] = raw.loc[i, "Farmer_ID"].str.replace("F", "F-", regex=False)
i = pick(0.01); raw.loc[i, "Farmer_ID"] = raw.loc[i, "Farmer_ID"].str.lower()
i = pick(0.01); raw.loc[i, "Farmer_ID"] = raw.loc[i, "Farmer_ID"].str.lstrip("F").str.lstrip("0")
# machine / entry errors
i = pick(0.003); raw.loc[i, "Fat_Pct"] = (raw.loc[i, "Fat_Pct"].astype(float) * 10).round(0)      # decimal missed
i = pick(0.002); raw.loc[i, "SNF_Pct"] = (raw.loc[i, "SNF_Pct"].astype(float) * 10).round(0)
i = pick(0.001); raw.loc[i, ["Fat_Pct", "SNF_Pct"]] = 0.0                                            # analyser glitch
i = pick(0.002); raw.loc[i, "Quantity_L"] = (raw.loc[i, "Quantity_L"].astype(float) * 1000).round(0)  # entered in ml
i = pick(0.001); raw.loc[i, "Quantity_L"] = -raw.loc[i, "Quantity_L"].astype(float)                  # sign error
i = pick(0.0005); raw.loc[i, "Quantity_L"] = rng.uniform(300, 900, len(i)).round(1)                 # extreme outlier
i = pick(0.01); raw.loc[i, "Rate_per_L"] = raw.loc[i, "Rate_per_L"].map(lambda x: f"Rs {x}")         # text in numeric col
# missing values
for c, frac in [("Fat_Pct", .006), ("SNF_Pct", .006), ("Quantity_L", .004), ("Rate_per_L", .003),
                ("Shift", .002), ("Village", .003), ("Added_Water_Pct", .01), ("Milk_Type", .002)]:
    i = pick(frac); raw.loc[i, c] = np.nan
# wrong year typos
i = pick(0.00003); raw.loc[i, "Date"] = "2062-" + raw.loc[i, "Date"].astype(str).str[-5:]
# test rows
test = raw.sample(25, random_state=1).copy()
test["Farmer_ID"] = "TEST"; test["Record_ID"] = [f"T{k:03d}" for k in range(25)]
raw = pd.concat([raw, test])
# exact duplicates (double upload of shift files)
dup = raw.sample(frac=0.012, random_state=2)
raw = pd.concat([raw, dup]).sample(frac=1, random_state=3).reset_index(drop=True)

# --------------------------------------------------------------------------------------
# 7. Save
# --------------------------------------------------------------------------------------
raw.to_csv(os.path.join(OUT, "milk_collection_raw.csv"), index=False)
cal_out = cal.copy(); cal_out["Date"] = cal_out.Date.dt.date
cal_out.to_csv(os.path.join(OUT, "season_calendar.csv"), index=False)
farmers[[c for c in farmers.columns if not c.startswith("_")]].to_csv(os.path.join(OUT, "farmers_master.csv"), index=False)
villages.to_csv(os.path.join(OUT, "villages_master.csv"), index=False)
dairies.merge(revisions, on="Dairy_Union", how="left").to_csv(os.path.join(OUT, "dairy_rate_revisions.csv"), index=False)
print(f"raw rows: {len(raw):,}   true rows: {len(truth):,}   farmers: {len(farmers)}   villages: {len(villages)}")
