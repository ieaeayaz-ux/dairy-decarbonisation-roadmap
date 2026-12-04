"""Step 2: optimise each technology scenario for the 2030 and 2045 CO2 prices.

Usage: python run_step2_scenarios.py
Output: results/scenarios.csv (sizes, energy, emissions, cost, abatement cost per scenario)

Abatement cost = (annual cost of scenario - annual cost of baseline) / (tonnes avoided),
computed without the CO2 price on gas, so it shows the cost of the technology itself.
A negative value means the scenario saves money even before any CO2 price.
'Net cost with CO2 price' shows the business case at that year's CO2 price.
"""
import logging
import warnings
from pathlib import Path

import pandas as pd
pd.set_option("display.width", 250)

from src import config as c
from src.model import run
from src.profiles import build_profiles

logging.getLogger("pypsa").setLevel(logging.ERROR)
logging.getLogger("linopy").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")
Path("results").mkdir(exist_ok=True)

df, cop_hp = build_profiles()
rows = []
for year, co2_price in c.CO2_PRICE_EUR_T.items():
    for name, techs in c.SCENARIOS.items():
        print(f"{year} {name} ...", end=" ", flush=True)
        r = run(df, cop_hp, techs, co2_price, year)
        rows.append({"year": year, "co2_price": co2_price, "scenario": name, **r})
        print("done")

res = pd.DataFrame(rows)
for year in res["year"].unique():
    m = res["year"] == year
    base = res[m & (res["scenario"] == "Baseline")].iloc[0]
    res.loc[m, "avoided_t"] = base["total_t"] - res.loc[m, "total_t"]
    res.loc[m, "extra_cost_keur"] = res.loc[m, "cost_excl_co2_keur"] - base["cost_excl_co2_keur"]
    res.loc[m, "net_cost_with_co2_keur"] = res.loc[m, "cost_total_keur"] - base["cost_total_keur"]
res["abatement_eur_t"] = (res["extra_cost_keur"] * 1000 / res["avoided_t"]).where(res["avoided_t"] > 1)
res = res.round(2)
res.to_csv("results/scenarios.csv", index=False)

cols = ["scenario", "pv_mwp", "battery_mwh", "hp_mw_heat", "air_hp_mw_heat", "eboiler_mw", "tank_mwh",
        "scope1_t", "scope2_t", "total_t", "avoided_t", "abatement_eur_t", "net_cost_with_co2_keur"]
for year in res["year"].unique():
    print(f"\n{year} (CO2 price {c.CO2_PRICE_EUR_T[year]} EUR/t on gas, "
          f"grid {c.GRID_EF_PROJECTION[year]} kg CO2/kWh on average)")
    print(res[res["year"] == year][cols].sort_values("abatement_eur_t").to_string(index=False))
print("\nSaved results/scenarios.csv")
