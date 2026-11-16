#!/usr/bin/env python
"""Submesoscale activity in the one-month test run on 2026-01-15 12:00: surface Rossby number and divergence.

Usage (moana_python environment):   python misc_scripts/plot_run_submesoscale.py
Writes "post-processing figs/run_submesoscale_2026-01-15.png".

Submesoscale eddies and filaments show as O(1) Rossby number ζ / f at the surface, a cyclonic skew of
its distribution, and strong surface convergence/divergence along fronts. The zoom box is a region of
strong fronts (SST contours) where small eddies form between the mesoscale eddies.

Panels
  a  ζ / f at the first w-level below the surface, whole domain, with the zoom box
  b  zoom: ζ / f with SST contours every 0.5 °C
  c  zoom: surface divergence (du/dx + dv/dy) / f   (xroms calls this "convergence")
  d  histogram of surface ζ / f over the whole domain (log scale), showing the cyclonic tail
ζ, divergence and f on the grid from xroms; u, v rotated from u_eastward, v_northward by xroms.
"""
import cmocean
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Rectangle

from run_figs_common import (ACCENT, DATE, FIG_W, HALO, HOUR, INK, INK2, MM, WHEN, axes_mm, colorbar, load_grid,
                             load_hour, map_axes, merc, panel_label, save, suptitle, tidy)

ZOOM_LON = (163.5, 171.5)       # north Tasman Sea: a field of small eddies between the mesoscale ones
ZOOM_LAT = (-38.0, -32.0)
RO_MAX = 0.5
FIG_H = 150

g = load_grid()
ds, xgrid = load_hour()
f_psi = xgrid.interp(xgrid.interp(ds.f, "X"), "Y")
ro = (ds.xroms.vort.isel(ocean_time=0, s_w=-2) / f_psi).values          # psi-points
ro = np.where(g.mask_psi.values == 1, ro, np.nan)
div = (ds.xroms.convergence.isel(ocean_time=0, s_rho=-1) / ds.f).values   # rho-points, du/dx + dv/dy
div = np.where(g.mask_rho.values == 1, div, np.nan)
sst = np.where(g.mask_rho.values == 1, ds.temp.isel(ocean_time=0, s_rho=-1).values, np.nan)
lon_p, lat_p = g.lon_psi.values, g.lat_psi.values
norm = TwoSlopeNorm(0, -RO_MAX, RO_MAX)
in_zoom = (g.lon_rho.values > ZOOM_LON[0]) & (g.lon_rho.values < ZOOM_LON[1]) & \
          (g.lat_rho.values > ZOOM_LAT[0]) & (g.lat_rho.values < ZOOM_LAT[1])
div_max = np.nanpercentile(abs(div[in_zoom]), 99)                         # colour range of panel c
norm_div = TwoSlopeNorm(0, -div_max, div_max)

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))

# a: whole domain
w = 56
h = w * (merc(float(g.lat_rho.max())) - merc(float(g.lat_rho.min()))) / (float(g.lon_rho.max()) - float(g.lon_rho.min()))
ax_a = axes_mm(fig, 14, FIG_H - 12 - h, w, h)
pm = ax_a.pcolormesh(lon_p, merc(lat_p), ro, cmap=cmocean.cm.balance, norm=norm, shading="nearest", rasterized=True)
map_axes(ax_a, g)
ax_a.add_patch(Rectangle((ZOOM_LON[0], merc(ZOOM_LAT[0])), ZOOM_LON[1] - ZOOM_LON[0],
                         merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0]), fc="none", ec=INK, lw=0.8, zorder=5))
ax_a.text(ZOOM_LON[0] - 0.3, merc(ZOOM_LAT[1]), "b, c", fontsize=7, fontweight="bold", ha="right", va="top",
          path_effects=HALO)
colorbar(fig, pm, (14, FIG_H - 12 - h - 13, w, 1.8), "ζ / f   (> 0 cyclonic)", extend="both")
panel_label(ax_a, "a", f"Surface Rossby number ζ / f, {DATE} {HOUR}")

# b, c: zoom
wz = 44
hz = wz * (merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0])) / (ZOOM_LON[1] - ZOOM_LON[0])
ax_b = axes_mm(fig, 82, FIG_H - 12 - hz, wz, hz)
ax_c = axes_mm(fig, 82 + wz + 6, FIG_H - 12 - hz, wz, hz)
ax_b.pcolormesh(lon_p, merc(lat_p), ro, cmap=cmocean.cm.balance, norm=norm, shading="nearest", rasterized=True)
cs = ax_b.contour(g.lon_rho, merc(g.lat_rho), sst, levels=np.arange(5, 25, 0.5), colors=INK, linewidths=0.3)
ax_b.text(0.02, 0.02, "contours: SST, 0.5 °C", transform=ax_b.transAxes, fontsize=5.5, path_effects=HALO)
pm_c = ax_c.pcolormesh(g.lon_rho, merc(g.lat_rho), div, cmap=cmocean.cm.curl, norm=norm_div, shading="nearest",
                       rasterized=True)
map_axes(ax_b, g, lon=ZOOM_LON, lat=ZOOM_LAT)
map_axes(ax_c, g, lon=ZOOM_LON, lat=ZOOM_LAT, lat_labels=False)
colorbar(fig, pm, (82, FIG_H - 12 - hz - 13, wz, 1.8), "ζ / f", extend="both")
colorbar(fig, pm_c, (82 + wz + 6, FIG_H - 12 - hz - 13, wz, 1.8), "divergence / f   (< 0 converging)", extend="both")
panel_label(ax_b, "b", "ζ / f and SST fronts")
panel_label(ax_c, "c", "Surface divergence / f")

# d: histogram of surface Ro over the whole domain
ax_d = axes_mm(fig, 82, 14, 92, 38)
vals = ro[~np.isnan(ro)]
bins = np.linspace(-3, 3, 121)
ax_d.hist(vals, bins=bins, color="#2a78d6", log=True)
ax_d.axvline(0, color=INK2, lw=0.5)
ax_d.set_xlabel("ζ / f at the surface")
ax_d.set_ylabel("Number of grid cells")
skew = np.mean(vals ** 3) / np.std(vals) ** 3
ax_d.text(0.98, 0.95, f"skewness {skew:.2f}\n|ζ / f| > 0.5 in {100 * np.mean(abs(vals) > 0.5):.1f} % of cells",
          transform=ax_d.transAxes, ha="right", va="top", fontsize=6)
tidy(ax_d)
panel_label(ax_d, "d", "Distribution of surface ζ / f, whole domain", x=-0.06)

suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN};  ζ, divergence from xroms; colour range of c: 99th percentile in the box",
         left=14)
save(fig, f"run_submesoscale_{DATE}.png")
print(f"zoom divergence/f 99th percentile {div_max:.2f};  surface zeta/f: 1st, 50th, 99th percentile {np.nanpercentile(vals, [1, 50, 99]).round(2)};  skewness {skew:.2f}")
