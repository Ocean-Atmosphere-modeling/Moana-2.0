#!/usr/bin/env python
"""Cook Strait at one moment of the forecast: surface current, temperature, salinity, sea level, vorticity.

Usage (moana_python environment):   python misc_scripts/plot_forecast_cook_strait.py 2026-11-11T18:30
Writes "post-processing figs/forecast_cook_strait_2026-11-11T1830.png". The argument is the time in UTC.

The history file (moana_his.nc) is hourly. A time between two records is interpolated linearly
between the hour before and the hour after (18:30 is the mean of 18:00 and 19:00).

Panels (top s-level, the surface)
  a  surface current speed, arrows every 3 cells (about 15 km)
  b  sea surface temperature
  c  sea surface salinity
  d  sea level
  e  relative vorticity divided by f:  (dv/dx - du/dy) / f; cells that touch land are left blank
"""
import sys

import cmocean
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import Normalize, TwoSlopeNorm

from forecast_figs_common import HIS, RUN_NAME
from run_figs_common import FIG_W, MM, axes_mm, colorbar, load_grid, map_axes, merc, mesh, panel_label, save, suptitle, vectors

when = pd.Timestamp(sys.argv[1])                      # UTC
EST = when - pd.Timedelta(hours=5)                    # US Eastern Standard Time, for the title
NZDT = when + pd.Timedelta(hours=13)                  # New Zealand Daylight Time, for the title
LON = (172.8, 176.4)
LAT = (-42.4, -40.2)

g = load_grid()
ocean = g.mask_rho.values == 1
box = ocean & (g.lon_rho.values > LON[0]) & (g.lon_rho.values < LON[1]) \
            & (g.lat_rho.values > LAT[0]) & (g.lat_rho.values < LAT[1])

# the surface fields at `when`: the two hourly records around it, then linear interpolation in time
his = xr.open_dataset(HIS)[["u_eastward", "v_northward", "temp", "salt", "zeta"]]
hours = his.sel(ocean_time=slice(when.floor("h"), when.ceil("h"))).isel(s_rho=-1).load()
now = hours.interp(ocean_time=when)
u = now.u_eastward.values                             # land is NaN in the file
v = now.v_northward.values
speed = np.hypot(u, v)
sst, sss, zeta = now.temp.values, now.salt.values, now.zeta.values

# relative vorticity on rho-points; pm = 1/dx and pn = 1/dy (the grid angle is zero: xi is east, eta is north).
# The differences need both neighbours, so cells next to land come out NaN.
dv_dx = np.gradient(v, axis=1) * g.pm.values
du_dy = np.gradient(u, axis=0) * g.pn.values
vort = (dv_dx - du_dy) / g.f.values


def limits(field, step):
    """Colour limits: 1st and 99th percentile of the field in the box, rounded outward to `step`."""
    lo, hi = np.nanpercentile(field[box], [1, 99])
    return np.floor(lo / step) * step, np.ceil(hi / step) * step


panels = (     # field, title, colour map, norm, colour bar label, extend
    (speed, "Surface current", cmocean.cm.speed, Normalize(0, 1.5), "Surface current (m s$^{-1}$)", "max"),
    (sst, "Sea surface temperature", cmocean.cm.thermal, Normalize(*limits(sst, 0.5)), "SST (°C)", "both"),
    (sss, "Sea surface salinity", cmocean.cm.haline, Normalize(*limits(sss, 0.05)), "Salinity", "both"),
    (zeta, "Sea level", cmocean.cm.balance, TwoSlopeNorm(0, -1, 1), "Sea level (m)", "both"),
    (vort, "Relative vorticity / f", cmocean.cm.curl, TwoSlopeNorm(0, -1, 1), "ζ / f", "both"),
)

# three panels on the top row, two centred on the bottom row
W, GAP, LEFT, ROW = 49, 9, 13, 62
H = W * (merc(LAT[1]) - merc(LAT[0])) / (LON[1] - LON[0])
FIG_H = 2 * ROW + 12
fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))
for k, (field, title, cmap, norm, label, extend) in enumerate(panels):
    row, col = divmod(k, 3)
    x = LEFT + col * (W + GAP) + (0.5 * (W + GAP) if row == 1 else 0)
    y = FIG_H - 14 - H - row * ROW
    ax = axes_mm(fig, x, y, W, H)
    pm = mesh(ax, g, field, cmap=cmap, norm=norm)
    if k == 0:
        vectors(ax, g, u, v, every=3, scale=8, key=0.5, key_pos=(0.74, 1.04))
    map_axes(ax, g, lon=LON, lat=LAT)
    colorbar(fig, pm, (x, y - 9, W, 1.8), label, extend=extend)
    panel_label(ax, "abcde"[k], title, x=-0.04)

suptitle(fig, f"{RUN_NAME}: Cook Strait surface\n{when:%a %d %b %Y %H:%M} UTC  =  {EST:%a %d %b %H:%M} EST (New York)"
              f"  =  {NZDT:%a %d %b %H:%M} NZDT (New Zealand)", left=LEFT)
save(fig, f"forecast_cook_strait_{when:%Y-%m-%dT%H%M}.png")
print(f"records used: {[str(t)[:16] for t in hours.ocean_time.values]}")
print(f"in the box: speed max {np.nanmax(speed[box]):.2f} m/s;  SST {np.nanmin(sst[box]):.2f} to {np.nanmax(sst[box]):.2f} °C;  "
      f"salinity {np.nanmin(sss[box]):.2f} to {np.nanmax(sss[box]):.2f};  sea level {np.nanmin(zeta[box]):.2f} to "
      f"{np.nanmax(zeta[box]):.2f} m;  vorticity/f {np.nanmin(vort[box]):.2f} to {np.nanmax(vort[box]):.2f}")
