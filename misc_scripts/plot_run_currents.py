#!/usr/bin/env python
"""Surface current of the one-month test run on 2026-01-15 12:00, with vectors.

Usage (moana_python environment):   python misc_scripts/plot_run_currents.py
Writes "post-processing figs/run_currents_2026-01-15.png".

Panels
  a  surface speed with arrows every 12 cells (about 60 km) and sea level contours every 0.2 m
  b  zoom on Cook Strait and the Kaikoura coast (box in a), arrows every 4 cells (about 20 km)
u_eastward and v_northward are the history file's own rho-point velocities (east and north).
"""
import cmocean
import numpy as np
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle

from run_figs_common import (DATE, HALO, HOUR, INK, WHEN, colorbar, load_grid, load_hour, map_axes,
                             map_figure, merc, mesh, panel_label, save, suptitle, vectors)

ZOOM_LON = (172.0, 178.0)
ZOOM_LAT = (-43.6, -39.6)

g = load_grid()
ds, _ = load_hour()
u = ds.u_eastward.isel(ocean_time=0, s_rho=-1).values
v = ds.v_northward.isel(ocean_time=0, s_rho=-1).values
zeta = ds.zeta.isel(ocean_time=0).values
speed = np.hypot(u, v)
ocean = g.mask_rho.values == 1

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12)
norm = Normalize(0, 1.0)
for ax in axs:
    pm = mesh(ax, g, speed, cmap=cmocean.cm.speed, norm=norm)

# a: whole domain, sea level contours
ax = axs[0]
cs = ax.contour(g.lon_rho, merc(g.lat_rho), np.where(ocean, zeta, np.nan),
                levels=np.arange(-1.6, 1.61, 0.2), colors=INK, linewidths=0.3)
ax.clabel(cs, fontsize=4.5, fmt=lambda z: f"{z:.1f}")
vectors(ax, g, u, v, every=12, scale=12, key=0.5)
ax.text(0.02, 0.02, "contours: sea level, 0.2 m (dashed < 0)", transform=ax.transAxes,
        fontsize=5.5, color=INK, path_effects=HALO)
ax.add_patch(Rectangle((ZOOM_LON[0], merc(ZOOM_LAT[0])), ZOOM_LON[1] - ZOOM_LON[0],
                       merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0]), fc="none", ec=INK, lw=0.8, zorder=5))
ax.text(ZOOM_LON[0] - 0.3, merc(ZOOM_LAT[1]), "b", fontsize=7, fontweight="bold", ha="right", va="top",
        path_effects=HALO)
map_axes(ax, g)

# b: zoom
ax = axs[1]
vectors(ax, g, u, v, every=4, scale=10, key=0.5)
map_axes(ax, g, lon=ZOOM_LON, lat=ZOOM_LAT, lat_labels=True)

for k, ax in enumerate(axs):
    colorbar(fig, pm, (14 + k * (w + 12), 26 - 13, w, 1.8), "Surface current (m s$^{-1}$)", extend="max")
panel_label(axs[0], "a", f"Surface current and sea level, {DATE} {HOUR}")
panel_label(axs[1], "b", "Cook Strait and the Kaikoura coast")
suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN}", left=14)
save(fig, f"run_currents_{DATE}.png")
print(f"surface speed max {np.nanmax(speed[ocean]):.2f} m/s;  sea level min {np.nanmin(zeta[ocean]):.2f} "
      f"max {np.nanmax(zeta[ocean]):.2f} m")
