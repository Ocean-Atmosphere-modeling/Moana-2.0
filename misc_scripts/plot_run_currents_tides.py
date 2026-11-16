#!/usr/bin/env python
"""Surface current (top row) and the tide in Cook Strait (bottom row) of the one-month test run, 2026-01-15.

A composite of plot_run_currents.py (panels a, b) and plot_run_tides.py (its maps b, c, d become c, d, e),
on the same page size as run_vorticity_2026-01-15.png (180 x 171 mm).

Usage (moana_python environment):   python misc_scripts/plot_run_currents_tides.py
Writes "post-processing figs/run_currents_tides_2026-01-15.png".

Panels
  a  surface speed on 2026-01-15 12:00, arrows every 12 cells, sea level contours every 0.2 m
  b  zoom on Cook Strait and the Kaikoura coast (box in a), arrows every 4 cells
  c  depth-mean current in Cook Strait at the hour of strongest southward flow on 2026-01-15
  d  the same at the hour of strongest northward flow
  e  mean of the 24 hours of 2026-01-15
"""
import cmocean
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle

from run_figs_common import (DATE, FIG_W, HALO, HOUR, INK, MM, RUN, WHEN, axes_mm, colorbar, load_grid, load_hour,
                             map_axes, merc, mesh, panel_label, save, suptitle, vectors)

ZOOM_LON, ZOOM_LAT = (172.0, 178.0), (-43.6, -39.6)          # panel b
POINT = (174.6, -41.4)                                        # Cook Strait point for the tide hours
TIDE_LON, TIDE_LAT = (172.8, 176.4), (-42.4, -40.2)           # panels c, d, e
FIG_H = 171

g = load_grid()
ocean = g.mask_rho.values == 1
lon0, lon1 = float(g.lon_rho.min()), float(g.lon_rho.max())
lat0, lat1 = float(g.lat_rho.min()), float(g.lat_rho.max())

# surface current at 12:00
ds, _ = load_hour()
u = ds.u_eastward.isel(ocean_time=0, s_rho=-1).values
v = ds.v_northward.isel(ocean_time=0, s_rho=-1).values
zeta = ds.zeta.isel(ocean_time=0).values
speed = np.hypot(u, v)

# depth-mean current through the day; hours of strongest southward and northward flow at POINT
day = xr.open_dataset(RUN)[["ubar_eastward", "vbar_northward"]].sel(ocean_time=DATE).load()
d = (g.lon_rho.values - POINT[0]) ** 2 + (g.lat_rho.values - POINT[1]) ** 2
d[~ocean] = np.inf
j, i = np.unravel_index(np.argmin(d), d.shape)
vbar_day = day.vbar_northward.isel(eta_rho=j, xi_rho=i).values
t_south = day.ocean_time.values[np.argmin(vbar_day)]
t_north = day.ocean_time.values[np.argmax(vbar_day)]

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))
norm = Normalize(0, 1.0)

# a, b: top row, bottom edge at 70 mm
w = (FIG_W - 14 - 4 - 12) / 2
h = w * (merc(lat1) - merc(lat0)) / (lon1 - lon0)
ax_a = axes_mm(fig, 14, 70, w, h)
pm = mesh(ax_a, g, speed, cmap=cmocean.cm.speed, norm=norm)
cs = ax_a.contour(g.lon_rho, merc(g.lat_rho), np.where(ocean, zeta, np.nan),
                  levels=np.arange(-1.6, 1.61, 0.2), colors=INK, linewidths=0.3)
ax_a.clabel(cs, fontsize=4.5, fmt=lambda z: f"{z:.1f}")
vectors(ax_a, g, u, v, every=12, scale=12, key=0.5)
ax_a.text(0.02, 0.02, "contours: sea level, 0.2 m (dashed < 0)", transform=ax_a.transAxes, fontsize=5.5,
          color=INK, path_effects=HALO)
ax_a.add_patch(Rectangle((ZOOM_LON[0], merc(ZOOM_LAT[0])), ZOOM_LON[1] - ZOOM_LON[0],
                         merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0]), fc="none", ec=INK, lw=0.8, zorder=5))
ax_a.text(ZOOM_LON[0] - 0.3, merc(ZOOM_LAT[1]), "b", fontsize=7, fontweight="bold", ha="right", va="top",
          path_effects=HALO)
map_axes(ax_a, g)
panel_label(ax_a, "a", f"Surface current and sea level, {DATE} {HOUR}")

hb = w * (merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0])) / (ZOOM_LON[1] - ZOOM_LON[0])
ax_b = axes_mm(fig, 14 + w + 12, 70, w, hb)
mesh(ax_b, g, speed, cmap=cmocean.cm.speed, norm=norm)
vectors(ax_b, g, u, v, every=4, scale=10, key=0.5)
map_axes(ax_b, g, lon=ZOOM_LON, lat=ZOOM_LAT)
panel_label(ax_b, "b", "Cook Strait and the Kaikoura coast")
colorbar(fig, pm, (14, 70 - 14, 2 * w + 12, 1.8), "Surface current (m s$^{-1}$)", extend="max")

# c, d, e: bottom row, depth-mean current in Cook Strait
wz = 44
hz = wz * (merc(TIDE_LAT[1]) - merc(TIDE_LAT[0])) / (TIDE_LON[1] - TIDE_LON[0])
snaps = ((day.sel(ocean_time=t_south), "c", f"Strongest southward flow, {np.datetime_as_string(t_south, 'm')[11:]}"),
         (day.sel(ocean_time=t_north), "d", f"Strongest northward flow, {np.datetime_as_string(t_north, 'm')[11:]}"),
         (day.mean("ocean_time"), "e", f"Mean of the 24 hours of {DATE}"))
for k, (snap, letter, title) in enumerate(snaps):
    ax = axes_mm(fig, 14 + k * (wz + 5), 8, wz, hz)
    ub, vb = snap.ubar_eastward.values, snap.vbar_northward.values
    pm = mesh(ax, g, np.hypot(ub, vb), cmap=cmocean.cm.speed, norm=norm)
    vectors(ax, g, ub, vb, every=3, scale=10, key=0.5, key_pos=(0.80, 0.08))
    ax.plot(POINT[0], merc(POINT[1]), "o", ms=3, mfc="white", mec=INK, mew=0.6, zorder=6)
    map_axes(ax, g, lon=TIDE_LON, lat=TIDE_LAT, lat_labels=(k == 0))
    panel_label(ax, letter, title, x=-0.04)
colorbar(fig, pm, (14 + 3 * wz + 2 * 5 + 2, 8, 1.8, hz), "Depth-mean current (m s$^{-1}$)", orientation="vertical",
         extend="max")

suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file: surface current (a, b) and the Cook Strait tide (c–e), {DATE}",
         left=14)
save(fig, f"run_currents_tides_{DATE}.png")
print(f"surface speed max {np.nanmax(speed[ocean]):.2f} m/s;  Cook Strait vbar on {DATE}: min {vbar_day.min():.2f} "
      f"at {np.datetime_as_string(t_south, 'm')}, max {vbar_day.max():.2f} at {np.datetime_as_string(t_north, 'm')}")
