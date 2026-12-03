# Milk Collection Quality & Pricing — Dataset Guide

**Nature of data:** Simulated. Indian dairies do not publish milk-collection records at the level of individual farmers and shifts, so these records were generated from publicly announced pricing structures. They were calibrated as follows:
- Rates follow the two-axis pricing rule (fat + SNF). Cow milk at 3.5% fat / 8.5% SNF works out to ≈ ₹37/L, and buffalo milk at 6% fat / 9% SNF to ≈ ₹54/L. These match DAHD's 2025–26 all-India procurement prices.
- The price-revision dates follow announced hikes by Amul, Sumul, Gokul, Verka (Punjab) and Nandini.
- Fat and SNF ranges follow BIS / NDDB norms for cow and buffalo milk.

Village names are real places used as collection-centre labels; the farmers and figures are fictional.
Suggested wording for your slides: *"Simulated dataset calibrated to published dairy procurement rates (DAHD, cooperative rate announcements)."*

**Coverage:** 1 Apr 2025 – 31 Oct 2026 (579 days), 2 shifts a day, 5 dairy unions, 20 collection centres, 200 farmers.
**Size:** ~217k rows in the raw file → ~210k rows after cleaning.

---

## Files

| File | What it is |
|---|---|
| `milk_collection_raw.csv` | Messy file, as exported from collection centres. **Start here for the cleaning demo.** |
| `milk_collection_clean.csv` | Output of `clean_data.py`, with 32 columns including derived features |
| `cleaning_log.csv` | Every cleaning step with rows before and after. Paste it into Presentation 2 or the report. |
| `farmers_master.csv` | One row per farmer: centre, milk type, herd size, join and exit dates |
| `villages_master.csv` | One row per centre: built-in profile (volume, quality, shift pattern, wedding sensitivity, trend) |
| `season_calendar.csv` | Daily calendar: season period, wedding intensity (0–1), agricultural season, festival |
| `dairy_rate_revisions.csv` | Price multiplier, wedding incentive and dated price hikes for each dairy |
| `generate_data.py` | Recreates the whole dataset (fixed seed = same output every run) |
| `clean_data.py` | Cleaning pipeline, from raw to clean |
| `check_patterns.py` | Draws `pattern_check.png`, a quick visual proof of each pattern |

---

## Columns — raw file

| Column | Description |
|---|---|
| Record_ID | Unique collection entry |
| Date | Collection date (mixed formats in raw) |
| Shift | Morning / Evening (mixed spellings in raw) |
| Dairy_Union, State, District | Cooperative union and its location |
| Centre_Code | Milk collection centre (MCC01–MCC20), machine-generated and reliable |
| Village | Village of the centre (typos in raw) |
| Farmer_ID | Farmer code F0001–F0200 (mixed formats in raw) |
| Milk_Type | Cow / Buffalo |
| Quantity_L | Litres poured |
| Fat_Pct, SNF_Pct | Fat % and solids-not-fat %, from the milk analyser |
| Added_Water_Pct | Added water detected by the analyser |
| Rate_per_L | ₹ paid per litre |
| Amount_Rs | Quantity × Rate |
| Status | Accepted / Rejected (rejected milk is paid ₹0) |

## Extra columns in the clean file
`Season_Period, Wedding_Intensity, Agri_Season, Festival, Season_Type (Wedding Season / Off-Season / Other), Year, Month, Month_Name, Year_Month, Weekday, Total_Solids_Pct, Fat_Kg, SNF_Kg, Quality_Grade (Low/Medium/High within milk type), Adulteration_Flag (Suspected if water > 5%)`

---

## Behaviours built into the data (what your EDA should discover)

| # | Pattern | How it shows up |
|---|---|---|
| 1 | **Wedding season → less supply** | Farmers sell milk to caterers and sweet shops, so collection drops ~25% (peak Nov–Dec and Jan–Feb). How strong the drop is depends on the village. |
| 2 | **Off-season → supply rises** | Chaturmas (Jul–Oct, no weddings) plus monsoon green fodder give the highest collection. |
| 3 | **Biological season** | Fat and SNF are highest in Dec–Jan and lowest in May–Jun. Buffalo milk varies more than cow milk. |
| 4 | **Quality varies by location** | Each centre has a High / Medium / Low quality level. Punjab and Kolhapur are buffalo-heavy (high fat); Mandya is cow-heavy. |
| 5 | **Morning vs evening** | 8 centres are morning-heavy (~63% of milk in the morning), 7 are evening-heavy (~41%) and 5 are balanced. Evening milk always has slightly higher fat. |
| 6 | **High volume but low price** | Boriavi, Kamrej, Shirol, Samrala and Srirangapatna pour the most litres but add 6–9% water, so fat and SNF fall and so does the rate. |
| 7 | **Low volume, premium price** | Vaso, Radhanagari and Karamsad have few litres but the highest ₹/L. |
| 8 | **Quality trends** | Some centres improve over time (Vaso, Bardoli, Samrala…) and some decline (Shirol, Mandvi, Malavalli…). |
| 9 | **Watering rises in wedding season** | Low-quality centres add more water when local demand is high. |
| 10 | **Price revisions** | Each dairy has step price hikes on fixed dates (see `dairy_rate_revisions.csv`). |
| 11 | **Retention incentive** | Sumul and Gokul pay an extra ₹1–1.5/L during wedding peaks to hold on to supply. |
| 12 | **SNF penalty and rejection** | ₹1 is deducted for every 0.1% SNF below 8.0. Milk with more than 14% water, fat below 2.7% or SNF below 6.9% is rejected (~1.2% of records). |
| 13 | **Pricing anomaly** | 3 farmers at Shirol are overpaid ₹4–7/L on evening shifts in Feb–Apr 2026. To catch them, fit a regression of rate on fat, SNF and max(0, 8 − SNF) for each dairy and month: F0111–F0113 come out as the top residual outliers. Without the penalty term, heavily watered farmers also get flagged (a good point to discuss). |
| 14 | **Farmer churn and absences** | ~6% of farmers join late, ~4% leave early, and each farmer skips 1–7% of shifts. |

## Problems planted in the raw file (for the cleaning marks)
Duplicate rows (~2,600) · test entries · Farmer_ID formats (`F-0012`, `f0012`, `12`) · 3 date formats · invalid year (2062) · Shift and Milk_Type spellings · village typos, case and whitespace · missing values in 8 columns · fat/SNF without the decimal point (68 instead of 6.8) · quantity entered in ml · negative quantity · analyser glitch (0% fat) · extreme quantity outliers · rate stored as text ("Rs 52.3").
