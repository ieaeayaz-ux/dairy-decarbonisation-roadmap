"""PyPSA model of the dairy's energy system for one year (8,760 h), in MW and MWh.

Network
    elec        grid import (delivered price), grid export (day-ahead price), PV, battery,
                electricity demand
    heat_lt     heat below 100 °C: gas boiler, heat pump, hot-water tank, demand
    heat_steam  steam: gas boiler only, demand
    gas         natural gas at gas price + CO2 price
    waste_heat  refrigeration condenser heat usable as heat-pump source (hourly limit)

The heat pump is a three-bus link: it takes electricity (bus0) and waste heat (bus2)
and delivers heat (bus1). PyPSA sizes the technologies allowed in a scenario at least
total annual cost (annualised investment + O&M + energy + CO2 price on gas).
"""
import numpy as np
import pandas as pd
import pypsa

from src import config as c


def annuity(rate, life):
    return rate / (1 - (1 + rate) ** -life)


def annual_capital_cost(tech):
    """EUR per year per kW (or kWh) installed, converted to per MW (or MWh)."""
    t = c.TECH[tech]
    return t["capex"] * (annuity(c.DISCOUNT_RATE, t["life"]) + t["fom"]) * 1000


def grid_ef(df, year):
    """Hourly grid CO2 intensity for a scenario year: 2023 pattern scaled to the projection."""
    ef = df["grid_ef_kg_kwh"]
    if year not in c.GRID_EF_PROJECTION:
        return ef
    return ef * c.GRID_EF_PROJECTION[year] / c.GRID_EF_2023_KG_PER_KWH


def ashp_cop(df):
    """Hourly COP of the air-source heat pump from outdoor temperature (Lorenz efficiency x Carnot)."""
    t_sink = c.ASHP_SINK_C + 273.15
    t_air = df["t_out_c"] + 273.15
    return (c.ASHP_LORENZ_EFF * t_sink / (t_sink - t_air)).clip(upper=4.0)


def build_network(df, cop_hp, techs, co2_price):
    n = pypsa.Network()
    n.set_snapshots(df.index)
    for bus in ["elec", "heat_lt", "heat_steam", "gas", "waste_heat"]:
        n.add("Bus", bus)

    # Demand (kWh per hour -> MW)
    n.add("Load", "elec_demand", bus="elec", p_set=df["elec_total_kwh"] / 1000)
    n.add("Load", "heat_lt_demand", bus="heat_lt", p_set=df["heat_lt_kwh"] / 1000)
    n.add("Load", "steam_demand", bus="heat_steam", p_set=df["heat_steam_kwh"] / 1000)

    # Grid: import at the delivered price, export (PV surplus) at the day-ahead price
    n.add("Generator", "grid_import", bus="elec", p_nom=20, marginal_cost=df["elec_price_eur_mwh"])
    n.add("Generator", "grid_export", bus="elec", p_nom=20, p_min_pu=-1, p_max_pu=0,
          marginal_cost=df["price_eur_mwh"])

    # Gas with CO2 price; boilers are existing plant (no investment)
    gas_eur_mwh_hi = c.GAS_PRICE_EUR_MWH_HS * c.HS_HI_RATIO
    n.add("Generator", "gas_supply", bus="gas", p_nom=50,
          marginal_cost=gas_eur_mwh_hi + co2_price * c.GAS_EF_KG_PER_KWH)   # kg/kWh = t/MWh
    n.add("Link", "boiler_lt", bus0="gas", bus1="heat_lt", p_nom=10, efficiency=c.BOILER_EFF)
    n.add("Link", "boiler_steam", bus0="gas", bus1="heat_steam", p_nom=10, efficiency=c.BOILER_EFF)

    # Usable refrigeration waste heat, hour by hour
    source_mw = df["waste_heat_kwh"] * c.HP_RECOVERY_FRACTION / 1000
    n.add("Generator", "waste_heat", bus="waste_heat", p_nom=source_mw.max(),
          p_max_pu=source_mw / source_mw.max())

    allow = lambda t: t in techs
    # PV, limited by the roof
    n.add("Generator", "pv", bus="elec", p_nom_extendable=allow("pv"),
          p_nom_max=c.PV_MAX_KWP / 1000 if allow("pv") else 0,
          p_max_pu=df["pv_max_kwh"] / c.PV_MAX_KWP, capital_cost=annual_capital_cost("pv"))
    # Battery: power and energy fixed in ratio BATTERY_HOURS
    eff = np.sqrt(c.BATTERY_ROUNDTRIP)
    n.add("StorageUnit", "battery", bus="elec", p_nom_extendable=allow("battery"),
          p_nom_max=np.inf if allow("battery") else 0, max_hours=c.BATTERY_HOURS,
          efficiency_store=eff, efficiency_dispatch=eff, cyclic_state_of_charge=True,
          capital_cost=annual_capital_cost("battery") * c.BATTERY_HOURS)
    # Heat pump: p_nom is electrical input; capital cost given per MW heat output
    n.add("Link", "heat_pump", bus0="elec", bus1="heat_lt", bus2="waste_heat",
          efficiency=cop_hp, efficiency2=-(cop_hp - 1),
          p_nom_extendable=allow("hp"), p_nom_max=np.inf if allow("hp") else 0,
          capital_cost=annual_capital_cost("hp") * cop_hp)
    # Electric boilers for hot water and for steam (one capacity each)
    for name, bus in [("eboiler_lt", "heat_lt"), ("eboiler_steam", "heat_steam")]:
        n.add("Link", name, bus0="elec", bus1=bus, efficiency=c.EBOILER_EFF,
              p_nom_extendable=allow("eboiler"), p_nom_max=np.inf if allow("eboiler") else 0,
              capital_cost=annual_capital_cost("eboiler"))
    # Air-source heat pump: COP from hourly outdoor temperature; capital cost per MW electrical
    # input (DEA basis); variable O&M per MWh heat = per MWh electricity x COP
    cop_air = ashp_cop(df)
    n.add("Link", "air_hp", bus0="elec", bus1="heat_lt", efficiency=cop_air.values,
          p_nom_extendable=allow("ashp"), p_nom_max=np.inf if allow("ashp") else 0,
          marginal_cost=(c.ASHP_VOM_EUR_MWH_HEAT * cop_air).values,
          capital_cost=annual_capital_cost("ashp"))
    # Hot-water tank
    hourly_loss = 1 - (1 - c.TANK_LOSS_PER_DAY) ** (1 / 24)
    n.add("Store", "tank", bus="heat_lt", e_nom_extendable=allow("tank"),
          e_nom_max=np.inf if allow("tank") else 0, e_cyclic=True,
          standing_loss=hourly_loss, capital_cost=annual_capital_cost("tank"))
    return n


def evaluate(n, df, co2_price, year=None):
    """Annual cost and emissions of a solved network."""
    gen = n.generators_t.p
    imp = gen["grid_import"]
    exp = -gen["grid_export"]
    gas = gen["gas_supply"]
    scope1 = (gas * c.GAS_EF_KG_PER_KWH).sum()                       # t CO2
    scope2 = (imp * grid_ef(df, year).values).sum()                  # t CO2, location-based
    total_cost = n.objective + n.objective_constant if hasattr(n, "objective_constant") else n.objective
    co2_cost = scope1 * co2_price
    sizes = {
        "pv_mwp": n.generators.p_nom_opt.get("pv", 0),
        "battery_mwh": n.storage_units.p_nom_opt.get("battery", 0) * c.BATTERY_HOURS,
        "hp_mw_heat": n.links.p_nom_opt.get("heat_pump", 0) * n.links.efficiency.get("heat_pump", 0),
        "tank_mwh": n.stores.e_nom_opt.get("tank", 0),
        "eboiler_mw": n.links.p_nom_opt.get("eboiler_lt", 0) + n.links.p_nom_opt.get("eboiler_steam", 0),
        "air_hp_mw_heat": n.links.p_nom_opt.get("air_hp", 0) * ashp_cop(df).min(),
    }
    hp_heat = (n.links_t.p1["heat_pump"] * -1).sum() if "heat_pump" in n.links_t.p1 else 0
    return {
        **{k: round(v, 3) for k, v in sizes.items()},
        "grid_import_gwh": imp.sum() / 1000,
        "grid_export_gwh": exp.sum() / 1000,
        "gas_gwh": gas.sum() / 1000,
        "hp_heat_gwh": hp_heat / 1000,
        "scope1_t": scope1,
        "scope2_t": scope2,
        "total_t": scope1 + scope2,
        "cost_total_keur": total_cost / 1000,
        "cost_excl_co2_keur": (total_cost - co2_cost) / 1000,
    }


def run(df, cop_hp, techs, co2_price, year=None):
    n = build_network(df, cop_hp, techs, co2_price)
    n.optimize(solver_name="highs", solver_options={"output_flag": False}, progress=False)
    return evaluate(n, df, co2_price, year)
