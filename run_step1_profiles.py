"""Step 1: build the hourly demand profiles and the emissions baseline.

Usage: python run_step1_profiles.py
Output:
    results/hourly_profiles.csv   8,760 rows, every demand category in kWh
    results/baseline.csv          annual energy and emissions of the current site
    figures/profiles_week.png     one winter and one summer week
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src import config as c
from src.profiles import build_profiles

Path("results").mkdir(exist_ok=True)
Path("figures").mkdir(exist_ok=True)

df, cop_hp = build_profiles()
df.to_csv("results/hourly_profiles.csv")

# --- Checks: annual totals must match config exactly ------------------------
annual_kwh = c.MILK_INTAKE_T * c.SPECIFIC_ENERGY_MWH_PER_T * 1000
assert abs(df["heat_total_kwh"].sum() - annual_kwh * (1 - c.ELEC_SHARE)) < 1
assert abs(df["elec_total_kwh"].sum() - annual_kwh * c.ELEC_SHARE) < 1
assert abs(df["heat_steam_kwh"].sum() / df["heat_total_kwh"].sum() - c.STEAM_SHARE) < 1e-9

# --- Baseline: gas boiler for all heat, grid for all electricity -------------
gas_kwh = df["heat_total_kwh"].sum() / c.BOILER_EFF
scope1_t = gas_kwh * c.GAS_EF_KG_PER_KWH / 1000
if "grid_ef_kg_kwh" in df:
    scope2_t = (df["elec_total_kwh"] * df["grid_ef_kg_kwh"]).sum() / 1000
    scope2_label = f"Scope 2 (location-based, hourly {c.GRID_YEAR} factors)"
else:
    scope2_t = df["elec_total_kwh"].sum() * c.GRID_EF_KG_PER_KWH / 1000
    scope2_label = "Scope 2 (location-based, annual UBA factor)"
baseline = pd.DataFrame([
    ("Useful heat", df["heat_total_kwh"].sum() / 1e6, "GWh"),
    ("  of which below 100 °C", df["heat_lt_kwh"].sum() / 1e6, "GWh"),
    ("  of which steam", df["heat_steam_kwh"].sum() / 1e6, "GWh"),
    ("Gas input", gas_kwh / 1e6, "GWh"),
    ("Electricity", df["elec_total_kwh"].sum() / 1e6, "GWh"),
    ("Scope 1 (gas)", scope1_t, "t CO2"),
    (scope2_label, scope2_t, "t CO2"),
    ("Total", scope1_t + scope2_t, "t CO2"),
], columns=["item", "value", "unit"])
baseline["value"] = baseline["value"].round(2)
baseline.to_csv("results/baseline.csv", index=False)

print(f"{c.SITE_NAME}, {c.MILK_INTAKE_T:,} t milk/year\n")
print(baseline.to_string(index=False))

# --- Heat-pump potential without storage -------------------------------------
hp_share = df["hp_heat_max_kwh"].sum() / df["heat_lt_kwh"].sum()
print(f"\nHeat pump COP ({c.HP_SOURCE_C:.0f} -> {c.HP_SINK_C:.0f} °C): {cop_hp:.2f}")
print(f"Refrigeration waste heat: {df['waste_heat_kwh'].sum() / 1e6:.1f} GWh/year")
print(f"Below-100 °C heat the heat pump could cover hour by hour, without storage: {hp_share:.1%}")
if "grid_ef_kg_kwh" in df:
    from src import grid
    _, adder = grid.load()
    e = df["elec_total_kwh"]
    scope2_hourly = (e * df["grid_ef_kg_kwh"]).sum() / 1000
    print(f"\nGrid {c.GRID_YEAR}: day-ahead mean {df['price_eur_mwh'].mean():.0f} EUR/MWh, "
          f"non-energy adder {adder:.0f} EUR/MWh, delivered mean {df['elec_price_eur_mwh'].mean():.0f} EUR/MWh")
    print(f"Grid CO2 intensity: mean {df['grid_ef_kg_kwh'].mean():.3f}, "
          f"min {df['grid_ef_kg_kwh'].min():.3f}, max {df['grid_ef_kg_kwh'].max():.3f} kg/kWh")
    print(f"Scope 2 with hourly factors ({c.GRID_YEAR}): {scope2_hourly:,.0f} t CO2 "
          f"(annual UBA {c.GRID_YEAR} factor would give {e.sum() * c.GRID_EF_2023_KG_PER_KWH / 1000:,.0f} t)")
    if "pv_max_kwh" in df:
        pv_ef = (df["pv_max_kwh"] * df["grid_ef_kg_kwh"]).sum() / df["pv_max_kwh"].sum()
        print(f"Grid CO2 intensity in hours when PV produces (PV-weighted): {pv_ef:.3f} kg/kWh")
if "pv_max_kwh" in df:
    pv = df["pv_max_kwh"]
    print(f"\nPV at roof limit ({c.PV_MAX_KWP / 1000:.1f} MWp): {pv.sum() / 1e6:.2f} GWh/year, "
          f"{pv.sum() / c.PV_MAX_KWP:.0f} kWh/kWp, "
          f"{pv.sum() / df['elec_total_kwh'].sum():.0%} of today's electricity demand")
    hp_elec = df["hp_elec_kwh"].sum()
    print(f"Heat-pump electricity at full waste-heat use: {hp_elec / 1e6:.2f} GWh/year "
          f"(site electricity would rise to {(df['elec_total_kwh'].sum() + hp_elec) / 1e6:.1f} GWh)")
print(f"Peak demand: heat {df['heat_total_kwh'].max() / 1000:.1f} MW, "
      f"electricity {df['elec_total_kwh'].max() / 1000:.1f} MW")

# --- Figure: one winter and one summer week ----------------------------------
fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharey=True)
for ax, start, title in [(axes[0], "2025-01-13", "Winter week"), (axes[1], "2025-07-14", "Summer week")]:
    week = df.loc[start:pd.Timestamp(start) + pd.Timedelta(days=7)] / 1000
    ax.plot(week.index, week["heat_lt_kwh"], label="Heat below 100 °C")
    ax.plot(week.index, week["heat_steam_kwh"], label="Steam")
    ax.plot(week.index, week["elec_total_kwh"], label="Electricity")
    ax.plot(week.index, week["hp_heat_max_kwh"], "--", label="Heat-pump limit (waste heat)")
    ax.set_title(title, loc="left")
    ax.set_ylabel("MW")
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=8, ncol=4, loc="lower center")
fig.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig("figures/profiles_week.png", dpi=150)
print("\nSaved results/hourly_profiles.csv, results/baseline.csv, figures/profiles_week.png")
