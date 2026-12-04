"""Hourly demand profiles (8,760 h) for the representative dairy.

Each demand category gets a dimensionless hourly shape, which is then scaled so that
its annual sum equals the annual demand from config.py. This keeps annual totals
exact and makes sensitivity runs (other splits, other sizes) a one-line change.

Time is local standard time (UTC+1) without daylight saving, so every day has 24 hours.
"""
import numpy as np
import pandas as pd

from src import config as c


def hourly_index():
    return pd.date_range(f"{c.YEAR}-01-01", periods=8760, freq="h", name="time")


def schedule_flags(idx):
    """Boolean flags for production hours, CIP hours and Sundays."""
    hour = idx.hour
    weekday = idx.weekday
    production_day = np.isin(weekday, c.PRODUCTION_DAYS)
    production = production_day & (hour >= c.SHIFT_START) & (hour < c.SHIFT_END)
    # CIP: 22:00-24:00 on a production day, and 00:00-06:00 on the morning after one
    yesterday_was_production = np.isin((weekday - 1) % 7, c.PRODUCTION_DAYS)
    cip = (production_day & (hour >= c.SHIFT_END)) | (yesterday_was_production & (hour < c.SHIFT_START))
    sunday = weekday == 6
    return pd.DataFrame({"production": production, "cip": cip, "sunday": sunday}, index=idx)


def outdoor_temperature(idx):
    """Fallback outdoor temperature for Kempten if PVGIS data cannot be loaded.

    Annual mean 8 °C, amplitude 10 K, coldest mid-January; daily amplitude 4 K, warmest at 15:00.
    """
    doy = idx.dayofyear.values
    hour = idx.hour.values
    annual = 8.0 + 10.0 * np.sin(2 * np.pi * (doy - 105) / 365)
    daily = 4.0 * np.sin(2 * np.pi * (hour - 9) / 24)
    return pd.Series(annual + daily, index=idx, name="t_out_c")


def normalise(shape):
    return shape / shape.sum()


def heat_profiles(idx, flags):
    """Useful heat demand in kWh per hour, split by use and by temperature level."""
    annual_heat_kwh = c.MILK_INTAKE_T * c.SPECIFIC_ENERGY_MWH_PER_T * (1 - c.ELEC_SHARE) * 1000

    # Pasteurisation: production hours, ramp up in the first hour and down in the last
    past = flags["production"].astype(float)
    past[(idx.hour == c.SHIFT_START) & flags["production"]] = 0.6
    past[(idx.hour == c.SHIFT_END - 1) & flags["production"]] = 0.7
    past[flags["sunday"]] = c.SUNDAY_BASE
    cip = flags["cip"].astype(float)
    standby = pd.Series(1.0, index=idx)

    shapes = {"pasteurisation": past, "cip": cip, "standby": standby}
    heat = pd.DataFrame({use: normalise(shapes[use]) * share * annual_heat_kwh
                         for use, share in c.HEAT_USES.items()}, index=idx)

    # Steam above 100 °C: 15 % of all heat, distributed like pasteurisation and CIP
    process = heat["pasteurisation"] + heat["cip"]
    steam = normalise(process) * c.STEAM_SHARE * annual_heat_kwh
    total = heat.sum(axis=1)
    out = pd.DataFrame({
        "heat_total_kwh": total,
        "heat_steam_kwh": steam,
        "heat_lt_kwh": total - steam,        # below 100 °C: heat-pump candidate
    }, index=idx)
    assert (out["heat_lt_kwh"] >= 0).all(), "steam share larger than process heat in some hours"
    return pd.concat([heat.add_prefix("heat_").add_suffix("_kwh"), out], axis=1)


def electricity_profiles(idx, flags, t_out):
    """Electricity demand in kWh per hour, split by use."""
    annual_elec_kwh = c.MILK_INTAKE_T * c.SPECIFIC_ENERGY_MWH_PER_T * c.ELEC_SHARE * 1000

    refrig = (1 + c.REFRIG_TEMP_SENSITIVITY * (t_out - 10)).clip(lower=0.7)
    processing = flags["production"].astype(float)
    processing[flags["sunday"]] = c.SUNDAY_BASE
    aux = flags["production"].astype(float).where(flags["production"], 0.25)

    shapes = {"refrigeration": refrig, "processing": processing, "auxiliaries": aux}
    elec = pd.DataFrame({use: normalise(shapes[use]) * share * annual_elec_kwh
                         for use, share in c.ELEC_USES.items()}, index=idx)
    elec = elec.add_prefix("elec_").add_suffix("_kwh")
    elec["elec_total_kwh"] = elec.sum(axis=1)
    return elec


def heat_pump_potential(elec, heat):
    """Upper limit of heat the heat pump can supply each hour without storage.

    Waste heat at the condenser = refrigeration electricity x (COP_refrigeration + 1).
    Only HP_RECOVERY_FRACTION of it is usable as heat-pump source (piping, part load,
    timing and temperature mismatch).
    A heat pump with COP_hp delivers COP_hp / (COP_hp - 1) units of heat per unit of
    source heat, so its output is limited by the waste heat available in that hour and
    by the below-100 °C demand in that hour.
    """
    t_sink = c.HP_SINK_C + 273.15
    t_source = c.HP_SOURCE_C + 273.15
    cop_hp = c.HP_CARNOT_EFF * t_sink / (t_sink - t_source)
    waste_heat = elec["elec_refrigeration_kwh"] * (c.REFRIG_COP + 1)
    usable_source = waste_heat * c.HP_RECOVERY_FRACTION
    source_limited = usable_source * cop_hp / (cop_hp - 1)
    hp_heat = np.minimum(source_limited, heat["heat_lt_kwh"])
    return pd.DataFrame({
        "waste_heat_kwh": waste_heat,
        "hp_heat_max_kwh": hp_heat,
        "hp_elec_kwh": hp_heat / cop_hp,
    }, index=elec.index), cop_hp


def build_profiles(use_pvgis=True):
    idx = hourly_index()
    flags = schedule_flags(idx)
    pv = None
    if use_pvgis:
        from src import pvgis
        weather = pvgis.load()
        weather.index = idx
        t_out = weather["t_out_c"].rename("t_out_c")
        pv = (weather["pv_kwh_per_kwp"] * c.PV_MAX_KWP).rename("pv_max_kwh")
        from src import grid
        g, _ = grid.load()
        g.index = idx
        pv = pd.concat([pv, g[["price_eur_mwh", "elec_price_eur_mwh", "grid_ef_kg_kwh"]]], axis=1)
    else:
        t_out = outdoor_temperature(idx)
    heat = heat_profiles(idx, flags)
    elec = electricity_profiles(idx, flags, t_out)
    hp, cop_hp = heat_pump_potential(elec, heat)
    parts = [flags, t_out, heat, elec, hp] + ([pv] if pv is not None else [])
    return pd.concat(parts, axis=1), cop_hp
