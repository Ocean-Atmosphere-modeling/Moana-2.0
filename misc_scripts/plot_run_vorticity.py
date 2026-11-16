#!/usr/bin/env python
"""Relative vorticity of the one-month test run on 2026-01-15 12:00, computed with xroms.

Adapted from misc_scripts/plot_ic_vorticity.py (initial condition) to the run's history file;
the grid file is now in /projects/f_omg_1/moa/moana/grid/.

Usage (moana_python environment):   python misc_scripts/plot_run_vorticity.py
Writes "post-processing figs/run_vorticity_2026-01-15.png".

The history file has u_eastward and v_northward on rho-points. ds.xroms.u and ds.xroms.v rotate them
back to the grid-aligned u and v on the u- and v-points; ds.xroms.vort then gives
zeta = dv/dx - du/dy on psi-points and w-levels (s_w). The figure shows zeta / f (no unit); f < 0 in the
southern hemisphere, so zeta / f > 0 is cyclonic.

The top and bottom w-levels have no derivative in xroms, so the maps use the first w-level below the
surface and the first w-level above the bottom.

Panels
  a  zeta / f, first w-level below the surface
  b  zeta / f, first w-level above the bottom
  c  zeta / f, west-east section along 40°S (dashed line in a), depth from the file's z_w
"""
import cmocean
import numpy as np
from matplotlib.colors import TwoSlopeNorm

from run_figs_common import (DATE, HALO, HOUR, INK, LAND, SECTION_LAT, WHEN, axes_mm, colorbar, depth_axis,
                             lat_label, load_grid, load_hour, map_axes, map_figure, merc, panel_label, save,
                             section_axes, section_row, set_lat_ticks, set_lon_ticks, suptitle)

g = load_grid()
ds, xgrid = load_hour()
vort = ds.xroms.vort.isel(ocean_time=0)                       # (s_w, eta_v, xi_u): psi-points, w-levels
f_psi = xgrid.interp(xgrid.interp(ds.f, "X"), "Y")            # f on psi-points
ro = (vort / f_psi).values
ocean = g.mask_psi.values == 1
ro = np.where(ocean, ro, np.nan)
lon, lat = g.lon_psi.values, g.lat_psi.values
hi = np.nanpercentile(abs(ro[1:-1]), 99)                      # colour range from the inner levels
norm = TwoSlopeNorm(0, -hi, hi)

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12, bottom=70)
for ax, k, letter, name in ((axs[0], -2, "a", "first w-level below the surface"),
                            (axs[1], 1, "b", "first w-level above the bottom")):
    pm = ax.pcolormesh(lon, merc(lat), ro[k], cmap=cmocean.cm.balance, norm=norm, shading="nearest",
                       rasterized=True)
    map_axes(ax, g, lat_labels=(ax is axs[0]))
    panel_label(ax, letter, f"ζ / f, {name}")
axs[0].axhline(merc(SECTION_LAT), color=INK, lw=0.8, ls=(0, (3, 1.5)))
axs[0].text(float(g.lon_rho.min()) + 0.3, merc(SECTION_LAT) + 0.3, "c", fontsize=7, fontweight="bold",
            path_effects=HALO)
colorbar(fig, pm, (14, 70 - 13, 2 * w + 12, 1.8), "ζ / f   (> 0 cyclonic in the southern hemisphere)",
         extend="both")

# c: section along 40°S on the w-levels (depth from the file's z_w at this hour)
j = section_row(ds, SECTION_LAT)                               # rho row; psi rows j-1 and j straddle it
z = -0.5 * (ds.z_w.isel(ocean_time=0, eta_rho=j).values[:, :-1] + ds.z_w.isel(ocean_time=0, eta_rho=j).values[:, 1:])
x = np.broadcast_to(lon[j - 1], z.shape)
ax = axes_mm(fig, 14, 12, 2 * w + 12, 34)
ax.pcolormesh(x[1:-1], z[1:-1], ro[1:-1, j - 1], cmap=cmocean.cm.balance, norm=norm, shading="gouraud",
              rasterized=True)
section_axes(ax, g)
depth_axis(ax, float(np.nanmax(z[0])))
panel_label(ax, "c", f"ζ / f along {lat_label(SECTION_LAT)} (dashed line in a)", x=-0.03)

suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN};  "
              f"ζ = dv/dx − du/dy from xroms, colour range: 99th percentile of |ζ / f|", left=14)
save(fig, f"run_vorticity_{DATE}.png")
inner = ro[1:-1][:, ocean]
print(f"zeta/f min {np.nanmin(inner):.2f}  max {np.nanmax(inner):.2f};  colour range ±{hi:.2f}")
