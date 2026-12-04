"""Hourly PV output and outdoor temperature from PVGIS (EU Joint Research Centre).

PVGIS API, seriescalc: hourly values for one weather year at the site, for a 1 kWp
system with the tilt, orientation and losses set in config.py. The result is saved to
data/pvgis_<year>.csv, so the API is called only once.

PVGIS times are in UTC; the model runs in local standard time (UTC+1), so values are
shifted by one hour.
Source: https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis_en
"""
from pathlib import Path

import pandas as pd
import requests

from src import config as c

API = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
CACHE = Path("data") / f"pvgis_{c.PVGIS_YEAR}.csv"


def download():
    params = {
        "lat": c.LATITUDE, "lon": c.LONGITUDE,
        "startyear": c.PVGIS_YEAR, "endyear": c.PVGIS_YEAR,
        "pvcalculation": 1, "peakpower": 1, "loss": c.PV_SYSTEM_LOSS_PCT,
        "angle": c.PV_TILT_DEG, "aspect": c.PV_AZIMUTH_DEG,
        "outputformat": "json",
    }
    r = requests.get(API, params=params, timeout=120)
    r.raise_for_status()
    hourly = pd.DataFrame(r.json()["outputs"]["hourly"])
    hourly["time_utc"] = pd.to_datetime(hourly["time"], format="%Y%m%d:%H%M")
    out = pd.DataFrame({
        "time_utc": hourly["time_utc"],
        "pv_kwh_per_kwp": hourly["P"] / 1000,   # W from a 1 kWp system, over one hour = kWh
        "t_out_c": hourly["T2m"],
    })
    CACHE.parent.mkdir(exist_ok=True)
    out.to_csv(CACHE, index=False)
    return out


def load():
    """PV output per kWp and outdoor temperature on the model's 8,760-hour index."""
    data = pd.read_csv(CACHE) if CACHE.exists() else download()
    if len(data) != 8760:
        raise ValueError(f"expected 8,760 hours from PVGIS, got {len(data)}")
    # UTC -> UTC+1: the last UTC hour of the year becomes the first local hour
    data = pd.concat([data.iloc[-1:], data.iloc[:-1]], ignore_index=True)
    return data[["pv_kwh_per_kwp", "t_out_c"]]
