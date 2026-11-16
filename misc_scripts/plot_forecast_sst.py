#!/usr/bin/env python
"""Forecast sea surface temperature, 10 to 14 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_sst.py
Writes "post-processing figs/forecast_sst_2026-11-10_2026-11-14.png".

Rows (one column per forecast day, daily means from moana_avg.nc)
  1  SST (top s-level of temp)
  2  SST change since 9 November, the last day before the forecast
"""
import cmocean
import numpy as np
from matplotlib.colors import Normalize, TwoSlopeNorm

from forecast_figs_common import DAY_BEFORE, DAYS, RUN_NAME, daily_mean, finish_row, map_rows
from run_figs_common import load_grid, mesh, save, suptitle

g = load_grid()
ocean = g.mask_rho.values == 1
sst_before = daily_mean(DAY_BEFORE).temp.isel(s_rho=-1).values

fig, rows = map_rows(g, nrows=2)
for k, day in enumerate(DAYS):
    sst = daily_mean(day).temp.isel(s_rho=-1).values
    change = sst - sst_before
    pm_sst = mesh(rows[0][k], g, sst, cmap=cmocean.cm.thermal, norm=Normalize(7, 21))
    pm_change = mesh(rows[1][k], g, change, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -1.5, 1.5))
    print(f"{day}: SST min {sst[ocean].min():.2f} max {sst[ocean].max():.2f} °C;  "
          f"change since {DAY_BEFORE}: min {change[ocean].min():.2f} max {change[ocean].max():.2f} °C")

finish_row(fig, g, rows[0], pm_sst, "Sea surface temperature, daily mean", "SST (°C)", extend="both")
finish_row(fig, g, rows[1], pm_change, "SST change since Mon 09 Nov", "SST change (°C)", extend="both")
suptitle(fig, f"{RUN_NAME}: sea surface temperature, daily means (UTC)")
save(fig, f"forecast_sst_{DAYS[0]}_{DAYS[-1]}.png")
