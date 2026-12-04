"""Hourly German day-ahead prices and grid CO2 intensity from Energy-Charts (Fraunhofer ISE).

API: https://api.energy-charts.info  (public, no key)
- /price?bzn=DE-LU            day-ahead price, EUR/MWh
- /public_power?country=de    net public generation by source, MW

Grid CO2 intensity per hour = sum(generation_fuel x fuel factor) / total generation.
Fuel factors set only the hourly shape: the annual mean (weighted by generation) is
scaled to the UBA consumption-based factor for the same year. Imports, exports and
plant-specific efficiencies are not modelled (stated in the README limitations).

Results are cached in data/grid_<year>.csv, so the API is called only once.
"""
from pathlib import Path

import pandas as pd
import requests

from src import config as c

API = "https://api.energy-charts.info"
CACHE = Path("data") / f"grid_{c.GRID_YEAR}.csv"
NOT_GENERATION = ("load", "residual", "share", "trading", "consumption")


def _get(endpoint, **params):
    params.update(start=f"{c.GRID_YEAR}-01-01T00:00+01:00", end=f"{c.GRID_YEAR}-12-31T23:59+01:00")
    r = requests.get(f"{API}/{endpoint}", params=params, timeout=180)
    r.raise_for_status()
    return r.json()


def _to_hourly_series(unix_seconds, values, name):
    s = pd.Series(values, index=pd.to_datetime(unix_seconds, unit="s", utc=True), name=name, dtype=float)
    return s.resample("1h").mean()


def download():
    price = _get("price", bzn="DE-LU")
    price_h = _to_hourly_series(price["unix_seconds"], price["price"], "price_eur_mwh")

    power = _get("public_power", country="de")
    gen = {}
    for p in power["production_types"]:
        if any(word in p["name"].lower() for word in NOT_GENERATION):
            continue
        gen[p["name"]] = _to_hourly_series(power["unix_seconds"], p["data"], p["name"])
    gen = pd.DataFrame(gen).clip(lower=0)          # pumped-storage pumping appears as negative
    print("Generation types used:", ", ".join(gen.columns))
    missing = [f for f in c.FUEL_EF_KG_PER_KWH if f not in gen.columns]
    if missing:
        print("Warning, fuel names not found in Energy-Charts data:", missing)

    total = gen.sum(axis=1)
    co2 = sum(gen[f] * ef for f, ef in c.FUEL_EF_KG_PER_KWH.items() if f in gen.columns)
    shape = co2 / total
    weighted_mean = (shape * total).sum() / total.sum()
    ef = shape * (c.GRID_EF_2023_KG_PER_KWH / weighted_mean)

    out = pd.DataFrame({"price_eur_mwh": price_h, "grid_ef_kg_kwh": ef.rename("grid_ef_kg_kwh")})
    out.index = out.index.tz_convert("Etc/GMT-1").tz_localize(None)   # local standard time, UTC+1
    out = out.loc[f"{c.GRID_YEAR}-01-01":f"{c.GRID_YEAR}-12-31 23:00"].interpolate(limit=3)
    CACHE.parent.mkdir(exist_ok=True)
    out.to_csv(CACHE, index_label="time")
    return out


def load():
    data = pd.read_csv(CACHE, index_col=0) if CACHE.exists() else download()
    if len(data) != 8760 or data.isna().any().any():
        raise ValueError(f"grid data: {len(data)} hours, {int(data.isna().sum().sum())} missing values")
    adder = c.ELEC_PRICE_DELIVERED_EUR_MWH - data["price_eur_mwh"].mean()
    data["elec_price_eur_mwh"] = data["price_eur_mwh"] + adder
    return data.reset_index(drop=True), adder
