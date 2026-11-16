#!/usr/bin/env python
"""The weather that drives the forecast: wind and surface heat flux, 10 to 14 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_weather.py
Writes "post-processing figs/forecast_weather_2026-11-10_2026-11-14.png".

The fields are the hourly values the model used (moana_qck.nc, from the IFS forcing file), averaged
over each day (00:00 to 23:00 UTC).

Rows (one column per forecast day)
  1  daily-mean 10 m wind speed, arrows of the daily-mean wind every 30 cells (about 150 km)
  2  daily-mean net surface heat flux (positive warms the ocean)
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize, TwoSlopeNorm

from forecast_figs_common import DAYS, QCK, RUN_NAME, arrows, finish_row, map_rows
from run_figs_common import load_grid, mesh, save, suptitle

g = load_grid()
ocean = g.mask_rho.values == 1
qck = xr.open_dataset(QCK)[["Uwind", "Vwind", "shflux"]]

fig, rows = map_rows(g, nrows=2)
for k, day in enumerate(DAYS):
    hours = qck.sel(ocean_time=day).load()
    speed = np.hypot(hours.Uwind, hours.Vwind).mean("ocean_time").values
    u = hours.Uwind.mean("ocean_time").values
    v = hours.Vwind.mean("ocean_time").values
    heat = hours.shflux.mean("ocean_time").values
    pm_wind = mesh(rows[0][k], g, speed, cmap=cmocean.cm.tempo, norm=Normalize(0, 16))
    arrows(rows[0][k], g, u, v, every=30, scale=120, key=10 if day == DAYS[-1] else None)
    pm_heat = mesh(rows[1][k], g, heat, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -300, 300))
    print(f"{day}: {hours.ocean_time.size} hours;  wind speed mean {speed[ocean].mean():.1f} max {speed[ocean].max():.1f} m/s;  "
          f"heat flux mean {heat[ocean].mean():.0f} W/m2")

finish_row(fig, g, rows[0], pm_wind, "10 m wind, daily mean", "Wind speed (m s$^{-1}$)", extend="max")
finish_row(fig, g, rows[1], pm_heat, "Net surface heat flux, daily mean (positive warms the ocean)",
           "Heat flux (W m$^{-2}$)", extend="both")
suptitle(fig, f"{RUN_NAME}: wind and surface heat flux used by the model, daily means (UTC)")
save(fig, f"forecast_weather_{DAYS[0]}_{DAYS[-1]}.png")
