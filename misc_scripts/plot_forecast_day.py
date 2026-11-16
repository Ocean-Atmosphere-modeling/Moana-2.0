#!/usr/bin/env python
"""One forecast day on one slide: SST, surface current and wind.

Usage (moana_python environment):   python misc_scripts/plot_forecast_day.py 2026-11-10
Writes "post-processing figs/forecast_day_2026-11-10.png". The argument is the day (UTC).

Panels (daily means, 00:00 to 24:00 UTC)
  a  sea surface temperature
  b  surface current speed; arrows are the current averaged over 16 by 16 cells (about 80 km)
  c  10 m wind speed used by the model, arrows of the daily-mean wind every 20 cells (about 100 km)
"""
import sys

import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize
from scipy.ndimage import uniform_filter

from forecast_figs_common import QCK, RUN_NAME, daily_mean, day_label, surface_current
from run_figs_common import colorbar, load_grid, map_axes, map_figure, mesh, panel_label, save, suptitle, vectors

day = sys.argv[1]
g = load_grid()
ocean = g.mask_rho.values == 1

avg = daily_mean(day)
sst = avg.temp.isel(s_rho=-1).values
u_east, v_north = surface_current(avg, g)
speed = np.hypot(u_east, v_north)
wind = xr.open_dataset(QCK)[["Uwind", "Vwind"]].sel(ocean_time=day).load()
wind_speed = np.hypot(wind.Uwind, wind.Vwind).mean("ocean_time").values
u_wind = wind.Uwind.mean("ocean_time").values
v_wind = wind.Vwind.mean("ocean_time").values

LEFT, GAP = 12, 9
fig, axs, (w, h) = map_figure(3, g=g, left=LEFT, gap=GAP)

pm_sst = mesh(axs[0], g, sst, cmap=cmocean.cm.thermal, norm=Normalize(7, 21))
pm_speed = mesh(axs[1], g, speed, cmap=cmocean.cm.speed, norm=Normalize(0, 0.6))
vectors(axs[1], g, uniform_filter(u_east, 16), uniform_filter(v_north, 16), every=16, scale=4, key=0.2,
        key_pos=(0.74, 1.035))
pm_wind = mesh(axs[2], g, wind_speed, cmap=cmocean.cm.tempo, norm=Normalize(0, 16))
vectors(axs[2], g, u_wind, v_wind, every=20, scale=180, key=10, key_pos=(0.74, 1.035))

bars = ((pm_sst, "SST (°C)", "both"), (pm_speed, "Surface current (m s$^{-1}$)", "max"),
        (pm_wind, "10 m wind speed (m s$^{-1}$)", "max"))
titles = ("Sea surface temperature", "Surface current", "10 m wind")
for k, ax in enumerate(axs):
    map_axes(ax, g, lat_labels=(k == 0))
    colorbar(fig, bars[k][0], (LEFT + k * (w + GAP), 13, w, 1.8), bars[k][1], extend=bars[k][2])
    panel_label(ax, "abc"[k], titles[k], x=-0.03)
suptitle(fig, f"{RUN_NAME}: {day_label(day)} 2026, daily means (UTC)", left=LEFT)
save(fig, f"forecast_day_{day}.png")
print(f"{day}: SST {sst[ocean].min():.2f} to {sst[ocean].max():.2f} °C;  surface speed max {speed[ocean].max():.2f} m/s;  "
      f"wind speed max {wind_speed[ocean].max():.1f} m/s")
