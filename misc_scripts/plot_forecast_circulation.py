#!/usr/bin/env python
"""Forecast sea level and surface currents, 10 to 14 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_circulation.py
Writes "post-processing figs/forecast_circulation_2026-11-10_2026-11-14.png".

The daily means (moana_avg.nc) average out most of the tide, so the maps show the slower circulation.

Rows (one column per forecast day)
  1  daily-mean sea level
  2  daily-mean surface current speed; arrows are the current averaged over 24 by 24 cells (about 120 km)
"""
import cmocean
import numpy as np
from matplotlib.colors import Normalize, TwoSlopeNorm
from scipy.ndimage import uniform_filter

from forecast_figs_common import DAYS, RUN_NAME, arrows, daily_mean, finish_row, map_rows, surface_current
from run_figs_common import load_grid, mesh, save, suptitle

g = load_grid()
ocean = g.mask_rho.values == 1

fig, rows = map_rows(g, nrows=2)
for k, day in enumerate(DAYS):
    avg = daily_mean(day)
    zeta = avg.zeta.values
    u_east, v_north = surface_current(avg, g)
    speed = np.hypot(u_east, v_north)
    pm_zeta = mesh(rows[0][k], g, zeta, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -0.7, 0.7))
    pm_speed = mesh(rows[1][k], g, speed, cmap=cmocean.cm.speed, norm=Normalize(0, 0.6))
    arrows(rows[1][k], g, uniform_filter(u_east, 24), uniform_filter(v_north, 24), every=24, scale=3, key=0.2 if day == DAYS[-1] else None)
    print(f"{day}: sea level min {zeta[ocean].min():.2f} max {zeta[ocean].max():.2f} m;  "
          f"surface speed max {speed[ocean].max():.2f} m/s")

finish_row(fig, g, rows[0], pm_zeta, "Sea level, daily mean", "Sea level (m)", extend="both")
finish_row(fig, g, rows[1], pm_speed, "Surface current, daily mean", "Surface current (m s$^{-1}$)", extend="max")
suptitle(fig, f"{RUN_NAME}: sea level and surface current, daily means (UTC)")
save(fig, f"forecast_circulation_{DAYS[0]}_{DAYS[-1]}.png")
