# Accelerated limestone weathering: equilibrium model

How much CO2 can water store as bicarbonate when it dissolves limestone under elevated CO2 pressure, and how much of it stays after the water meets air?

Main reaction: CaCO3 + CO2 + H2O -> Ca2+ + 2 HCO3-

## Equilibria used
Henry's law (CO2 gas to CO2*), first and second carbonate dissociation (K1, K2), calcite solubility (Ksp), water dissociation (Kw), and the charge balance.

## Model steps
1. Reactor: water in equilibrium with calcite at a fixed CO2 pressure (Ksp imposed).
2. Degassing: calcium held fixed, CO2* brought to air level (420 ppm); calcite saturation checked, not imposed.

Stored CO2 = DIC - [Ca2+] (only the carbon taken from the gas counts; the carbon from calcite was already mineral carbon).

## Assumptions
25 C, concentrations instead of activities, pure water as starting point, equilibrium only (no dissolution kinetics).

## Run
pip install -r requirements.txt
python weathering_model.py
