"""Figures and the roadmap table from results/scenarios.csv.

Usage: python make_figures.py
Output:
    results/pathway.csv            incremental steps of the roadmap, per year
    figures/abatement_curve.png    incremental abatement cost of each roadmap step (2030, 2045)
    figures/emissions.png          Scope 1 and Scope 2 along the roadmap (2030, 2045)

Each roadmap step adds technologies to the previous one (order in config.PATHWAY).
Incremental abatement cost = extra annual cost (without CO2 price) / extra tonnes avoided.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src import config as c

res = pd.read_csv("results/scenarios.csv")
Path("figures").mkdir(exist_ok=True)

rows = []
for year in sorted(res["year"].unique()):
    r = res[res["year"] == year].set_index("scenario")
    for prev, step in zip(c.PATHWAY[:-1], c.PATHWAY[1:]):
        d_t = r.loc[prev, "total_t"] - r.loc[step, "total_t"]
        d_cost = (r.loc[step, "cost_excl_co2_keur"] - r.loc[prev, "cost_excl_co2_keur"]) * 1000
        rows.append({"year": year, "step": step, "added_to": prev, "avoided_t": round(d_t, 1),
                     "extra_cost_eur": round(d_cost), "abatement_eur_t": round(d_cost / d_t, 1) if d_t > 1 else None,
                     "total_t_after": round(r.loc[step, "total_t"], 1)})
path = pd.DataFrame(rows)
path.to_csv("results/pathway.csv", index=False)
print(path.to_string(index=False))

# Abatement cost curve: bar width = tonnes avoided, height = EUR per tonne
YMIN, YMAX = -400, 400      # axis limits; values beyond them are written on the bar
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, year in zip(axes, sorted(path["year"].unique())):
    p = path[path["year"] == year]
    x = 0
    for _, row in p.iterrows():
        if row["avoided_t"] <= 1:
            continue
        h = row["abatement_eur_t"]
        shown = max(min(h, YMAX), YMIN)          # very cheap steps with few tonnes are clipped
        ax.bar(x, shown, width=row["avoided_t"], align="edge", edgecolor="white")
        label = row["step"].replace("PV + HP + ", "+ ").replace("PV + heat pump", "+ heat pump")
        if shown != h:
            label += f" ({h:,.0f} €/t)"
        ax.text(x + row["avoided_t"] / 2, shown / 2, label, ha="center", va="center", fontsize=7, rotation=90)
        x += row["avoided_t"]
    ax.set_ylim(YMIN * 1.05, YMAX * 1.05)
    ax.axhline(0, color="grey", linewidth=0.8)
    ax.axhline(c.CO2_PRICE_EUR_T[year], color="black", linestyle="--", linewidth=0.8)
    ax.text(x, c.CO2_PRICE_EUR_T[year], f" CO$_2$ price {c.CO2_PRICE_EUR_T[year]} €/t", va="bottom", ha="right", fontsize=8)
    ax.set_title(f"{year}", loc="left")
    ax.set_xlabel("t CO$_2$ avoided per year (cumulative)")
axes[0].set_ylabel("Incremental abatement cost (€/t CO$_2$)")
fig.suptitle("Roadmap steps for the dairy: cost per tonne avoided", x=0.01, ha="left")
fig.tight_layout()
fig.savefig("figures/abatement_curve.png", dpi=150)

# Emissions along the roadmap
fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
for ax, year in zip(axes, sorted(res["year"].unique())):
    r = res[res["year"] == year].set_index("scenario").loc[c.PATHWAY]
    labels = [s.replace("PV + HP + ", "+ ").replace("PV + heat pump", "+ heat pump") for s in c.PATHWAY]
    ax.bar(labels, r["scope1_t"], label="Scope 1 (gas)")
    ax.bar(labels, r["scope2_t"], bottom=r["scope1_t"], label="Scope 2 (grid, location-based)")
    ax.set_title(f"{year} (grid {c.GRID_EF_PROJECTION[year]} kg CO$_2$/kWh)", loc="left")
    ax.tick_params(axis="x", labelrotation=30, labelsize=8)
axes[0].set_ylabel("t CO$_2$ per year")
axes[0].legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig("figures/emissions.png", dpi=150)
print("\nSaved results/pathway.csv, figures/abatement_curve.png, figures/emissions.png")
