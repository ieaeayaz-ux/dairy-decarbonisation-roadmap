# Decarbonisation roadmap for a German dairy: PV, heat pumps, storage and electric boilers

**Question:** For a representative German fresh-products dairy, which combination of rooftop PV, battery, waste-heat heat pump, air-source heat pump, electric boiler and hot-water storage reduces Scope 1 and Scope 2 emissions at the lowest cost, and in which order should they be built towards 2030 and 2045?

The model is an hourly (8,760 h) energy system optimisation in [PyPSA](https://pypsa.org): for each scenario it chooses the technology sizes with the lowest total annual cost (annualised investment, operation, energy and CO₂ price on gas).

## Key results

![Incremental abatement cost of each roadmap step](figures/abatement_curve.png)

![Emissions along the roadmap](figures/emissions.png)

| Roadmap step | 2030: emissions (t CO₂/a) | Incremental cost (€/t, without CO₂ price) | 2045: emissions (t CO₂/a) | Incremental cost (€/t) |
|---|---:|---:|---:|---:|
| Baseline: grid + gas boiler | 5,650 | | 4,956 | |
| + PV, 2.0 MWp (full roof) | 5,494 | −1,047 | 4,918 | −4,366 |
| + waste-heat heat pump (1.2–1.3 MW heat) | 3,803 | 13 | 3,013 | 16 |
| + air-source heat pump | 3,536 | 147 | 1,199 | 174 |
| + electric boiler and hot-water tank | 3,536 | (not built) | 1,045 | 218 |

CO₂ price on gas: 125 €/t in 2030, 350 €/t in 2045. Full results: `results/scenarios.csv`, `results/pathway.csv`.

1. **PV and the waste-heat heat pump come first.** Together they cut emissions by a third in 2030 and save about €380,000 per year at a CO₂ price of 125 €/t. PV pays for itself even without a CO₂ price, because every PV kWh replaces electricity bought at 178 €/MWh.
2. **The heat pump beats the gas boiler in every hour of the year.** Even in the dirtiest grid hour of 2023 (0.786 kg CO₂/kWh), it emits 0.200 kg CO₂ per kWh of heat against 0.226 kg for the boiler; on average 57 % less.
3. **The air-source heat pump is the step that matters for 2045.** In 2030 it is at break-even with the CO₂ price (147 €/t against 125 €/t), so only a small unit is built; at 350 €/t in 2045 it more than doubles the reduction. The full roadmap cuts 2045 emissions by 79 % and saves about €1.19 million per year.
4. **The remaining 2045 emissions are a tariff problem, not a technology problem.** About 710 t of gas remain, mostly for steam. In 2045, gas steam costs 134 €/MWh; an electric boiler paying the spot price plus 83 €/MWh of grid fees and levies is only cheaper when the spot price is below about 50 €/MWh, which happened in 1,328 hours (15 %) of 2023. Reduced or time-varying network charges for flexible loads would let the boiler run more and close most of the gap.
5. **Storage is mostly not worth building.** The battery is never built: PV almost never exceeds the dairy's own demand, and daily price spreads do not pay back 400 €/kWh. The hot-water tank is built only together with the electric boiler, to shift cheap electricity hours into heat demand.
6. **A full PV roof only offsets the heat pump's extra electricity.** The roof yields 2.13 GWh per year; the heat pumps add 2.24 GWh of demand. In addition, the grid is 26 % cleaner in the hours when PV produces (0.282 against 0.379 kg CO₂/kWh), so each PV kWh saves less CO₂ than an annual average factor would suggest.

## The representative dairy

| Item | Value | Source |
|---|---|---|
| Products | Market milk, yoghurt, fresh cheese (no UHT, no powder) | Defines the temperature levels |
| Milk intake | 100,000 t per year | Assumption; German average about 250,000 t per dairy (BMEL) |
| Specific energy use | 0.30 MWh per t milk (9 GWh electricity, 21 GWh heat) | EU BAT conclusions, food, drink and milk industries (2019): 0.1–0.6 MWh/t for market milk; 30/70 split is an assumption |
| Heat below 100 °C | 85 % (pasteurisation, cleaning-in-place, hot water) | HTST pasteurisation at 72–75 °C; steam share is an assumption |
| Refrigeration | 40 % of electricity | DEFRA dairy sector report |
| Schedule | Monday to Saturday, two shifts 06:00–22:00, cleaning every night after production | Documented dairy example (EPA Ireland licence) |
| Location | Kempten (Allgäu), Bavaria | Assumption: dairy region |

Baseline: 23.3 GWh of gas (4,737 t CO₂) and 9 GWh of electricity (3,359 t CO₂ with hourly 2023 grid factors).

## Method

**Hourly demand profiles** (`src/profiles.py`). Each demand category gets an hourly shape from the production schedule, scaled so that its annual sum matches the totals above exactly. Refrigeration electricity rises with outdoor temperature.

**Waste-heat heat pump.** The refrigeration plant rejects electricity × (cooling COP + 1) = 14.4 GWh per year at about 35 °C. Half of it is assumed usable as heat-pump source (`HP_RECOVERY_FRACTION = 0.5`); the heat pump lifts it to 80 °C with a COP of 3.92 (50 % of the Carnot COP). The available waste heat limits the heat pump hour by hour.

**Air-source heat pump.** COP calculated every hour from the outdoor temperature: 47 % Lorenz efficiency × Carnot COP for 80 °C supply (about 2.1 at 0 °C).

**Weather, prices and grid** (`src/pvgis.py`, `src/grid.py`). Everything uses 2023, so sun, temperature, prices and grid emissions match hour by hour:
- PV output and outdoor temperature: PVGIS, south-facing roof at 15°, 14 % losses (1,067 kWh/kWp).
- Day-ahead prices and generation by fuel: Energy-Charts (Fraunhofer ISE). The delivered electricity price is the hourly spot price plus a constant 83 €/MWh, so that the annual mean equals the BDEW industrial price of 178 €/MWh. Exported PV earns only the spot price.
- Hourly grid CO₂ intensity: generation by fuel × typical fuel factors, scaled so that the annual mean equals UBA's 0.379 kg/kWh for 2023. For 2030 and 2045 the hourly pattern is scaled to UBA's projections (0.103 and 0.0247 kg/kWh).

**Optimisation** (`src/model.py`). PyPSA network with an electricity bus (grid, PV, battery), a hot-water bus (gas boiler, both heat pumps, electric boiler, tank), a steam bus (gas boiler, electric boiler) and a waste-heat bus that limits the waste-heat heat pump. Each scenario allows a set of technologies and sizes them at least annual cost (8 % real discount rate), solved with HiGHS.

**Emissions.** Scope 1: gas × 0.203 kg CO₂/kWh (UBA). Scope 2: location-based, hourly grid intensity × electricity bought; exported PV is not credited.

## Validation

- **Waste-heat coverage against real plants.** With recovery fractions of 0.3, 0.5 and 0.8, the heat pump covers 30.6 %, 49.2 % and 76.5 % of the heat below 100 °C. The 0.3 case matches the 31 % of cleaning heat measured at the Ennstalmilch demonstration plant (Austria); the 0.8 case approaches a New Zealand dairy that covers all secondary hot water with recovered heat.
- **Energy balances.** Annual heat and electricity totals match the inputs exactly (checked in `run_step1_profiles.py`).
- **PV and grid data.** PV yield of 1,067 kWh/kWp is within the expected range for southern Germany; the 2023 mean day-ahead price (95 €/MWh) matches the published German average.

## Inputs and sources

| Input | Value | Source |
|---|---|---|
| PV investment | 750 €/kWp, O&M 1.5 %/a, 25 years | BMWK/Fraunhofer ISE study on large rooftop PV (1.5–5 MW) |
| Battery | 400 €/kWh, O&M 2 %/a, 15 years, 90 % round trip, 2 h | Fraunhofer ISE |
| Waste-heat heat pump | 941 €/kW heat, 20 years | Danish Energy Agency, Technology Data for Industrial Process Heat |
| Air-source heat pump | 2,118 €/kW electric input, 3.22 €/MWh heat, 20 years | Danish Energy Agency, medium-temperature industrial heat pump (cost proxy) |
| Electric boiler | 150 €/kW electric, 99 %, 20 years | Danish Energy Agency, Technology Data for Electricity and District Heating |
| Hot-water tank | 100 €/kWh, 1 % loss per day, 20 years | Assumption between DEA small and large tank values |
| Electricity price | 178 €/MWh delivered | BDEW Strompreisanalyse 10/2025, industry 0.16–20 GWh/a |
| Gas price | 45 €/MWh (higher heating value) | Assumption |
| CO₂ price on gas | 125 €/t (2030), 350 €/t (2045) | UBA Rahmendatenpapier 2026. The dairy's boilers (about 3 MW) are below the 20 MW threshold of the EU ETS, so the national CO₂ price and later ETS2 apply |
| Grid CO₂ intensity | 0.379 (2023), 0.103 (2030), 0.0247 (2045) kg/kWh | UBA; projections: UBA Treibhausgas-Projektionen 2024 |
| Natural gas emission factor | 0.203 kg CO₂/kWh | UBA |

## Limitations

- **A representative dairy, not a real one.** Demand, schedule and the steam share are assumptions within published ranges; a real site would replace them with metered data.
- **Waste-heat recovery fraction.** The most influential assumption; results are shown for 0.3, 0.5 and 0.8.
- **Hourly grid factors are averages, not marginal values.** They show how clean the grid is in an hour, not which power plant responds to the dairy's extra load.
- **2030 and 2045 grids are the 2023 pattern, scaled.** A cleaner grid would also change the daily pattern; 2045 also keeps 2023 electricity prices. The 2023 factor is consumption-based, the projections generation-based.
- **Cost inputs.** Gas price and air-source heat pump cost are a placeholder and a proxy; the tank cost is an assumption.
- **No grid connection limits, part-load efficiencies or start-up constraints** are modelled.

## Run

```bash
pip install -r requirements.txt
python run_step1_profiles.py    # profiles, baseline, downloads PVGIS and Energy-Charts data once
python run_step2_scenarios.py   # 10 scenarios x 2 years, a few minutes
python make_figures.py          # roadmap table and figures
```

All parameters are in `src/config.py`, each with its source or marked as an assumption.

## References

- BAT conclusions, food, drink and milk industries (Commission Implementing Decision (EU) 2019/2031): https://www.legislation.gov.uk/eudn/2019/2031/annex/division/4/2020-12-31
- BMEL dairy structure statistics: https://www.bmel-statistik.de/ernaehrung/strukturberichte
- DEFRA, dairy sector energy report: https://www.grimsby.ac.uk/documents/defra/sectrep-dairy.pdf
- EPA Ireland, dairy licence documentation (operating schedule): https://epawebapp.epa.ie/licences/lic_eDMS/090151b28011f7d3.pdf
- Ennstalmilch heat-pump demonstration (ENOUGH project): https://enough-emissions.eu/wp-content/uploads/2026/02/Report-on-Dairy-Demonstrators.pdf
- Danish Energy Agency, technology data catalogues: https://ens.dk/en/analyses-and-statistics/technology-data
- UBA, CO₂ emission factor of German electricity: https://www.umweltbundesamt.de/themen/co2-emissionen-pro-kilowattstunde-strom-2025-nur
- UBA, emission factors (natural gas): https://www.umweltbundesamt.de/system/files/medien/384/bilder/dateien/8_tab_emissionsfaktoren_2025-12-18.pdf
- UBA, Treibhausgas-Projektionen 2024 (technical annex): https://www.umweltbundesamt.de/system/files/medien/11850/publikationen/projektionen_technischer_anhang_0.pdf
- PVGIS: https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis_en
- Energy-Charts API: https://api.energy-charts.info

## Data licences

PVGIS: European Commission, Joint Research Centre. Energy-Charts: Fraunhofer ISE, CC BY 4.0. Emission factors and projections: Umweltbundesamt. Technology data: Danish Energy Agency.

## Author

Işıl Eda Ayaz, M.Sc. Environmental Engineering, Technical University of Munich
