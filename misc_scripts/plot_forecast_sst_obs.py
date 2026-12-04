#!/usr/bin/env python
"""Forecast sea surface temperature against satellite SST (OSTIA), 10 to 14 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_sst_obs.py
Writes "post-processing figs/forecast_sst_obs_2026-11-10_2026-11-14.png".
Needs the OSTIA file from scripts/download_sst_obs.py.

Rows (one column per forecast day, daily means)
  1  model SST change since 9 November, the last day before the forecast
  2  OSTIA SST change since 9 November
  3  model SST minus OSTIA SST
"""
import cmocean
from matplotlib.colors import TwoSlopeNorm

from forecast_figs_common import DAY_BEFORE, DAYS, RUN_DAYS, RUN_NAME, finish_row, map_rows, model_sst, ostia_on_grid
from run_figs_common import load_grid, mesh, save, suptitle

g = load_grid()
model = model_sst()
obs = ostia_on_grid(g)
before = RUN_DAYS.index(DAY_BEFORE)

change_norm = TwoSlopeNorm(0, -1.5, 1.5)
fig, rows = map_rows(g, nrows=3)
for k, day in enumerate(DAYS):
    d = RUN_DAYS.index(day)
    pm_model = mesh(rows[0][k], g, model[d] - model[before], cmap=cmocean.cm.balance, norm=change_norm)
    pm_obs = mesh(rows[1][k], g, obs[d] - obs[before], cmap=cmocean.cm.balance, norm=change_norm)
    pm_diff = mesh(rows[2][k], g, model[d] - obs[d], cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -2, 2))

finish_row(fig, g, rows[0], pm_model, "Model: SST change since Mon 09 Nov", "SST change (°C)", extend="both")
finish_row(fig, g, rows[1], pm_obs, "Satellite (OSTIA): SST change since Mon 09 Nov", "SST change (°C)", extend="both")
finish_row(fig, g, rows[2], pm_diff, "Model minus satellite (OSTIA)", "SST difference (°C)", extend="both")
suptitle(fig, f"{RUN_NAME}: SST against satellite, daily means (UTC)")
save(fig, f"forecast_sst_obs_{DAYS[0]}_{DAYS[-1]}.png")
