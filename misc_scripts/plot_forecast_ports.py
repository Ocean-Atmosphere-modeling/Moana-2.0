#!/usr/bin/env python
"""Forecast sea level at eight ports, hourly, 10 to 15 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_ports.py
Writes "post-processing figs/forecast_ports_2026-11-10_2026-11-14.png".

Sea level is the hourly zeta of moana_qck.nc at the ocean cell nearest to each port, minus the mean
of that cell over the whole 14-day run, so each curve is the tide (plus any surge) about zero.
The grid is 5 km, so harbours are not resolved: the cell is the nearest open-coast cell.

Panels
  left   map of the ports (colour: model depth)
  right  one sea level curve per port, all on the same axes limits
"""
import cmocean
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import LogNorm

from forecast_figs_common import DAYS, QCK, RUN_NAME
from run_figs_common import (ACCENT, FIG_W, HALO, INK, INK2, MM, axes_mm, load_grid, map_axes, merc, mesh, save,
                             suptitle, tidy)

PORTS = {                      # name: (lon, lat)
    "Auckland": (174.80, -36.83),
    "Tauranga": (176.18, -37.63),
    "New Plymouth": (174.03, -39.05),
    "Wellington": (174.78, -41.28),
    "Nelson": (173.27, -41.25),
    "Lyttelton": (172.72, -43.60),
    "Dunedin": (170.65, -45.82),
    "Bluff": (168.35, -46.62),
}
MAP_LON = (165.5, 179.5)
MAP_LAT = (-48.0, -34.0)
FIG_H = 113

g = load_grid()
ocean = g.mask_rho.values == 1
zeta = xr.open_dataset(QCK).zeta

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))

# left: map of the ports
map_w = 56
map_h = map_w * (merc(MAP_LAT[1]) - merc(MAP_LAT[0])) / (MAP_LON[1] - MAP_LON[0])
ax_map = axes_mm(fig, 12, 16, map_w, map_h)
mesh(ax_map, g, g.h.values, cmap=cmocean.cm.deep, norm=LogNorm(10, 5000), alpha=0.55)
map_axes(ax_map, g, lon=MAP_LON, lat=MAP_LAT)

# right: one panel per port, 4 rows by 2 columns
panel_w, panel_h, x0, y_top = 43, 16.5, 84, FIG_H - 14
t0, t1 = np.datetime64(DAYS[0]), np.datetime64(DAYS[-1]) + np.timedelta64(1, "D")
for n, (name, (lon, lat)) in enumerate(PORTS.items()):
    # the ocean cell nearest to the port
    dist = np.hypot((g.lon_rho.values - lon) * np.cos(np.radians(lat)), g.lat_rho.values - lat) * 111.2   # km
    dist[~ocean] = np.inf
    j, i = np.unravel_index(np.argmin(dist), dist.shape)
    series = zeta.isel(eta_rho=j, xi_rho=i).load()
    level = (series - series.mean()).sel(ocean_time=slice(t0, t1))

    row, col = divmod(n, 2)
    ax = axes_mm(fig, x0 + col * (panel_w + 5), y_top - panel_h - row * (panel_h + 7.5), panel_w, panel_h)
    ax.axhline(0, color=INK2, lw=0.4)
    ax.plot(level.ocean_time, level, color="#2a78d6", lw=0.9)
    ax.set_xlim(t0, t1)
    ax.set_ylim(-1.8, 1.8)
    ax.set_yticks([-1, 0, 1])
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d"))
    ax.grid(axis="x", color=INK2, lw=0.3, alpha=0.4)
    if row < 3:
        ax.set_xticklabels([])
    if col == 1:
        ax.set_yticklabels([])
    tidy(ax)
    tide_range = float(level.max() - level.min())
    ax.text(0, 1.03, name, transform=ax.transAxes, fontsize=6.5, fontweight="bold", va="bottom")
    ax.text(1, 1.03, f"range {tide_range:.1f} m", transform=ax.transAxes, fontsize=6, ha="right", va="bottom",
            color=INK2)

    ax_map.plot(g.lon_rho.values[j, i], merc(g.lat_rho.values[j, i]), "o", ms=3.5, mfc=ACCENT, mec=INK, mew=0.5,
                zorder=6)
    right = name in ("Tauranga", "Wellington", "Lyttelton", "Dunedin")       # label side that stays over the sea
    ax_map.text(g.lon_rho.values[j, i] + (0.35 if right else -0.35), merc(g.lat_rho.values[j, i]), name,
                fontsize=6, ha="left" if right else "right", va="center", path_effects=HALO, zorder=7)
    print(f"{name:13s} cell ({j}, {i}) {dist[j, i]:5.1f} km from the port, h = {g.h.values[j, i]:6.1f} m;  "
          f"level {float(level.min()):+.2f} to {float(level.max()):+.2f} m")

fig.text((x0 - 9) / FIG_W, 0.5, "Sea level about the run mean (m)", rotation=90, fontsize=7, ha="center", va="center")
fig.text((x0 + panel_w + 2.5) / FIG_W, 2 / FIG_H, "Day of November 2026, ticks at 00:00 UTC (NZDT = UTC + 13 h)",
         fontsize=6.5, ha="center")
suptitle(fig, f"{RUN_NAME}: hourly sea level at eight ports, {DAYS[0]} to {DAYS[-1]}")
save(fig, f"forecast_ports_{DAYS[0]}_{DAYS[-1]}.png")
