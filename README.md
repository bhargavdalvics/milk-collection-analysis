# Milk Collection Quality and Pricing Analysis

AAT project for **Data Exploration and Visualization (23CS5PCDEV)**, Dept. of CSE, B. M. S. College of Engineering, Bengaluru (Sep 2026 – Jan 2027).
Guide: Thejaswini D, Assistant Professor.

| Member | USN | Part |
| --- | --- | --- |
| Ayushkumar | 1WA24CS074 | Introduction, data acquisition and cleaning |
| Bhargav Dalvi | 1WA24CS084 | Exploratory tools: trends, seasons and shifts |
| Ashish Kumar Sinha | 1WA24CS064 | EDA techniques: quality, price and suppliers |
| Ashish Kumar Gupta | 1WA24CS063 | Visualization dashboard and findings |

- Project report: [`report/DEV_AAT_Report_Milk_Collection_Analysis.pdf`](report/DEV_AAT_Report_Milk_Collection_Analysis.pdf)
- EDA notebook: [`EDA_notebook.ipynb`](EDA_notebook.ipynb)
- Dashboard: open `website/index.html` in a browser (works offline)

> The dataset is **simulated** and calibrated to published DAHD procurement prices and dairy rate announcements, because farmer-level collection records are not public. `generate_data.py` reproduces it exactly (fixed seed).


The Python scripts analyse the CSV files in `data/`. The website then displays every result: charts, tables, printed output and the code that produced them.

## Folder layout
```
data/                  ← put CSV files here (7 included)
generate_data.py       ← creates the simulated dairy dataset (optional)
clean_data.py          ← raw → clean file + cleaning_log.csv
analysis.py            ← all analysis functions (pandas + plotly)
build_website.py       ← runs analysis.py on EVERY CSV in data/ → website/site_data.js
check_patterns.py      ← quick matplotlib check image (pattern_check.png)
website/index.html     ← open this in a browser
DATA_DICTIONARY.md     ← columns, built-in patterns, planted data problems
```

## Run it
```bash
pip install -r requirements.txt
python generate_data.py     # optional: rebuild the dataset
python clean_data.py        # optional: re-clean the raw file
python build_website.py     # REQUIRED after any change to data/ or analysis.py
```
Then double-click `website/index.html`. You don't need the internet or a server.

## Using the website
- **Dataset menu**: every CSV in `data/`. Files with the milk-collection columns (★) get the full four-member analysis. Any other CSV gets an automatic EDA report.
- **Dairy filter**: re-runs every chart for Amul, Sumul, Gokul, Verka or Nandini. (The Python precomputes each one.)
- **Member 1–4 sections**: one per presenter, with speaker notes and the rubric item each section covers. Click a name on the Overview page to edit it.
- On every result card:
  - **▶ Python output** shows what Python prints.
  - **🐍 Python code** shows the exact function that made it.
  - **▦ Table** shows the result as a sortable table, and **⬇ CSV** downloads it.
- **Data Explorer**: search rows and build your own charts live.
- **Open another CSV**: explore any file from your computer in the browser.

To analyse a new dataset, copy it into `data/` and run `python build_website.py` again.
