"""All model parameters in one place, each with its source or marked as an assumption.

Change values here, never inside the other scripts, so every scenario is traceable.
"""

# --- Site ------------------------------------------------------------------
SITE_NAME = "Representative fresh-products dairy (market milk, yoghurt, fresh cheese)"
LATITUDE = 47.72    # Kempten (Allgäu), a Bavarian dairy region (assumption: location)
LONGITUDE = 10.31
YEAR = 2025         # calendar used for the 8,760 hours (non-leap year)

MILK_INTAKE_T = 100_000             # t raw milk per year (assumption, mid-sized German dairy)
SPECIFIC_ENERGY_MWH_PER_T = 0.30    # BAT conclusions FDM 2019, market milk: 0.1-0.6 MWh/t
ELEC_SHARE = 0.30                   # assumption; sensitivity 0.20 and 0.40

# --- Heat demand (useful heat) -----------------------------------------------
HEAT_USES = {                       # share of annual useful heat (assumption)
    "pasteurisation": 0.60,         # follows production shifts
    "cip": 0.30,                    # cleaning-in-place, night after each production day
    "standby": 0.10,                # hot-water losses, near-continuous
}
STEAM_SHARE = 0.15                  # share of useful heat needed as steam above 100 °C (assumption)

# --- Electricity demand ------------------------------------------------------
ELEC_USES = {                       # share of annual electricity (assumption)
    "refrigeration": 0.40,          # DEFRA dairy sector report: >40 % of electricity in a modern milk plant
    "processing": 0.35,             # pumps, separation, compressed air; follows production (assumption)
    "auxiliaries": 0.25,            # packaging, lighting, offices; production plus night base (assumption)
}
REFRIG_TEMP_SENSITIVITY = 0.02      # +2 % refrigeration load per K above 10 °C (assumption)

# --- Production schedule -----------------------------------------------------
PRODUCTION_DAYS = [0, 1, 2, 3, 4, 5]   # Monday to Saturday (Python weekday numbers)
SHIFT_START, SHIFT_END = 6, 22          # two 8-hour shifts, 06:00-22:00
# CIP runs 22:00-06:00 in the night after each production day.
SUNDAY_BASE = 0.10                      # Sunday processing load relative to a production hour (assumption)

# --- Gas boiler (baseline) ---------------------------------------------------
BOILER_EFF = 0.90                   # assumption, modern condensing boiler; sensitivity 0.85 and 0.92
GAS_EF_KG_PER_KWH = 0.203           # UBA: 56,325 kg CO2/TJ natural gas (lower heating value)

# --- Electricity grid ----------------------------------------------------------
GRID_EF_KG_PER_KWH = 0.344          # UBA 2025, CO2 per kWh electricity consumed (annual, for comparison)
GRID_YEAR = 2023                    # same year as PVGIS weather, so sun, temperature and grid match by hour
GRID_EF_2023_KG_PER_KWH = 0.379     # UBA: CO2 per kWh electricity consumed in Germany, 2023
# Direct CO2 per kWh electricity by fuel, used only for the hourly SHAPE; the annual mean is
# then scaled to the UBA 2023 value (assumption, typical German plant values)
FUEL_EF_KG_PER_KWH = {
    "Fossil brown coal / lignite": 1.10,
    "Fossil hard coal": 0.85,
    "Fossil coal-derived gas": 0.85,
    "Fossil oil": 0.80,
    "Fossil gas": 0.40,
    "Waste": 0.40,
}
ELEC_PRICE_DELIVERED_EUR_MWH = 178  # BDEW Strompreisanalyse 10/2025: industry 0.16-20 GWh/a, new contracts,
                                    # incl. electricity tax; hourly day-ahead 2023 + constant adder
                                    # calibrated to this annual mean

# --- Gas and CO2 price -----------------------------------------------------------
GAS_PRICE_EUR_MWH_HS = 45           # placeholder assumption, per MWh higher heating value (Hs)
HS_HI_RATIO = 1.11                  # natural gas Hs/Hi; EF and boiler efficiency are per Hi
CO2_PRICE_EUR_T = {2030: 125, 2045: 350}   # UBA Rahmendatenpapier 2026, central projection
CO2_PRICE_RANGE_2030 = (60, 380)    # published ETS2 projections (Bundestag research service)

# --- Refrigeration waste heat and heat pump -----------------------------------
REFRIG_COP = 3.0                    # cooling COP of the ammonia plant (assumption)
HP_SOURCE_C = 35.0                  # condenser temperature of the refrigeration plant
HP_SINK_C = 80.0                    # heat-pump supply temperature for hot water and CIP
HP_CARNOT_EFF = 0.50                # share of the Carnot COP reached in practice (assumption, 0.4-0.6)
HP_RECOVERY_FRACTION = 0.50         # share of condenser heat usable as heat-pump source (assumption);
                                    # sensitivity 0.30 and 0.80 (SUSMILK design: 80 % of available waste heat)

# --- Rooftop PV -----------------------------------------------------------------
ROOF_AREA_M2 = 10_000               # usable roof area (estimate: 12,500 m2 gross x 80 % usable);
                                    # sensitivity 7,500 and 12,500 m2
M2_PER_KWP = 5.0                    # planning rule (Teagasc dairy solar guidance)
PV_MAX_KWP = ROOF_AREA_M2 / M2_PER_KWP
PV_TILT_DEG = 15                    # low-slope industrial roof, south-facing (assumption)
PV_AZIMUTH_DEG = 0                  # PVGIS convention: 0 = south
PV_SYSTEM_LOSS_PCT = 14             # PVGIS default system losses
PVGIS_YEAR = 2023                   # weather year for PV output and outdoor temperature (non-leap)

# --- Investment and operation (scenario model) -----------------------------------
DISCOUNT_RATE = 0.08                # real, industrial hurdle rate (assumption); sensitivity 0.06 and 0.10
TECH = {
    # capex in EUR per kW (PV: per kWp; heat pump: per kW heat output) or per kWh (storage)
    "pv":      {"capex": 750,  "fom": 0.015,    "life": 25},  # BMWK/Fraunhofer large rooftop study
    "battery": {"capex": 400,  "fom": 0.02,     "life": 15},  # per kWh; Fraunhofer ISE; sensitivity 300
    "hp":      {"capex": 941,  "fom": 0.000931, "life": 20},  # per kW heat; DEA industrial process heat
    "tank":    {"capex": 100,  "fom": 0.01,     "life": 20},  # per kWh heat; assumption, range 50-200
    "eboiler": {"capex": 150,  "fom": 0.0073,   "life": 20},  # per kW electric; DEA el & DH: 0.14 MEUR/MW 2030,
                                                              # fixed O&M 1,100 EUR/MW/a
    "ashp":    {"capex": 2118, "fom": 0.0,      "life": 20},  # per kW ELECTRIC input; DEA industrial process heat,
                                                              # medium-temperature heat pump (<100 °C), 2020 EUR,
                                                              # used as cost proxy for an air-source unit
}
EBOILER_EFF = 0.99                  # DEA: 98-99 % net annual efficiency
ASHP_LORENZ_EFF = 0.47              # DEA: 1 MW air-source unit; applied to the Carnot COP (approximation)
ASHP_SINK_C = 80.0                  # supply temperature, as for the waste-heat heat pump
ASHP_VOM_EUR_MWH_HEAT = 3.22        # DEA variable O&M, EUR per MWh heat

# Roadmap order for the incremental abatement cost curve (each step adds to the previous one)
PATHWAY = ["Baseline", "PV", "PV + heat pump", "PV + HP + air HP", "Full electrification"]

# Grid CO2 intensity in the scenario years: the 2023 hourly pattern is scaled so that its
# generation-weighted annual mean equals the projection (simplification, see README)
GRID_EF_PROJECTION = {2030: 0.103, 2045: 0.0247}   # UBA Treibhausgas-Projektionen 2024, kg CO2/kWh
BATTERY_HOURS = 2.0                 # storage duration at full power (assumption; range 1-4 h)
BATTERY_ROUNDTRIP = 0.90            # round-trip efficiency (assumption; range 0.85-0.95)
TANK_LOSS_PER_DAY = 0.01            # share of stored heat lost per day (assumption; range 0.005-0.02)

SCENARIOS = {                       # technologies the optimiser may build in each scenario
    "Baseline":         [],
    "PV":               ["pv"],
    "PV + battery":     ["pv", "battery"],
    "Heat pump":        ["hp"],
    "PV + heat pump":   ["pv", "hp"],
    "Heat pump + tank": ["hp", "tank"],
    "All together":     ["pv", "battery", "hp", "tank"],
    "PV + HP + e-boiler":        ["pv", "hp", "eboiler"],
    "PV + HP + air HP":          ["pv", "hp", "ashp"],
    "Full electrification":      ["pv", "battery", "hp", "tank", "eboiler", "ashp"],
}
