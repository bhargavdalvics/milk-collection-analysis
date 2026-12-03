"""check_patterns.py - one-page visual check that every simulated behaviour is present."""
import pandas as pd, matplotlib.pyplot as plt, seaborn as sns
d = pd.read_csv("data/milk_collection_clean.csv", parse_dates=["Date"])
vm = pd.read_csv("data/villages_master.csv")
sns.set_theme(style="whitegrid", font_scale=0.9)
fig, ax = plt.subplots(3, 2, figsize=(15, 15))

daily = d.groupby("Date").agg(L=("Quantity_L", "sum")).join(
    d.groupby("Date").Wedding_Intensity.first())
a = ax[0, 0]; a.plot(daily.index, daily.L.rolling(7).mean(), color="#1f4e79")
a2 = a.twinx(); a2.fill_between(daily.index, daily.Wedding_Intensity, color="#e07b39", alpha=.25, step="mid")
a2.set_ylim(0, 3); a2.set_yticks([]); a.set_title("1. Daily litres (7-day avg) vs wedding season (orange)"); a.set_ylabel("Litres / day")

s = d.groupby(["Season_Type", "Date"]).Quantity_L.sum().groupby(level=0).mean()
ax[0, 1].bar(s.index, s.values, color=["#2e8b57", "#999", "#e07b39"]); ax[0, 1].set_title("2. Avg litres per day by season type")

vs = d.groupby("Village").agg(L=("Quantity_L", lambda x: x.sum() / d.Date.nunique()),
                              rate=("Rate_per_L", lambda x: x[x > 0].mean()),
                              water=("Added_Water_Pct", "mean")).join(vm.set_index("Village").Quality_Level)
a = ax[1, 0]
sns.scatterplot(data=vs, x="L", y="rate", hue="Quality_Level", size="water", sizes=(40, 400),
                palette={"H": "#2e8b57", "M": "#c9a227", "L": "#c0392b"}, ax=a)
for v, r in vs.iterrows(): a.annotate(v, (r.L, r.rate), fontsize=7, xytext=(4, 3), textcoords="offset points")
a.set_title("3. Villages: volume vs avg rate (bubble = added water %)"); a.set_xlabel("Litres / day"); a.set_ylabel("Avg Rs / L")

ms = d.pivot_table(index="Village", columns="Shift", values="Quantity_L", aggfunc="sum")
ms = (ms.Morning / ms.sum(axis=1)).sort_values()
ax[1, 1].barh(ms.index, ms.values - .5, left=.5, color=["#e07b39" if x < .47 else "#1f4e79" if x > .57 else "#999" for x in ms])
ax[1, 1].axvline(.5, color="k", lw=.8); ax[1, 1].set_title("4. Morning share of milk by village (<0.5 = evening-heavy)")

acc = d[d.Status == "Accepted"]
sm = acc.sample(6000, random_state=1)
sns.scatterplot(data=sm, x="Fat_Pct", y="Rate_per_L", hue="Dairy_Union", style="Milk_Type", s=10, alpha=.5, ax=ax[2, 0])
ax[2, 0].set_title("5. Rate per litre vs fat % (two-axis pricing)")

q = acc.groupby(["Month", "Milk_Type"]).Fat_Pct.mean().unstack()
q.plot(ax=ax[2, 1], marker="o"); ax[2, 1].set_title("6. Avg fat % by calendar month (winter high, summer low)")
plt.tight_layout(); plt.savefig("pattern_check.png", dpi=110)
