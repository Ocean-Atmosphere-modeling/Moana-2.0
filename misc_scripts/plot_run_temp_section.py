#!/usr/bin/env python
"""Temperature section of the one-month test run on 2026-01-15 12:00, along 40°S.

Usage (moana_python environment):   python misc_scripts/plot_run_temp_section.py
Writes "post-processing figs/run_temp_section_2026-01-15.png".

Panels
  a  SST map with the section line
  b  temperature along 40°S, full depth (square-root depth axis); depth is the file's z_rho at this hour
  c  the same section, upper 300 m (linear depth axis)
Land (the North Island between about 174°E and 177°E) is the axes colour; the s-levels follow the bottom.
"""
import cmocean
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import Normalize

from run_figs_common import (DATE, HALO, HOUR, INK, SECTION_LAT, WHEN, axes_mm, colorbar, depth_axis, lat_label,
                             load_grid, load_hour, map_axes, merc, mesh, panel_label, save, section_axes,
                             section_row, suptitle, tidy, MM, FIG_W)

TOP = 300.0   # m, depth of the zoom panel
FIG_H = 150   # mm

g = load_grid()
ds, _ = load_hour()
j = section_row(ds, SECTION_LAT)
temp = ds.temp.isel(ocean_time=0).values
sst = temp[-1]
ocean = g.mask_rho.values == 1
sec = np.where(ocean[j], temp[:, j, :], np.nan)                # (s_rho, xi)
z = -ds.z_rho.isel(ocean_time=0, eta_rho=j).values              # depth, m, positive down
x = np.broadcast_to(g.lon_rho.values[j], z.shape)
norm = Normalize(0, np.ceil(np.nanpercentile(sst[ocean], 99)))          # sections: full temperature range
norm_sst = Normalize(np.floor(np.nanpercentile(sst[ocean], 1)), np.ceil(np.nanpercentile(sst[ocean], 99)))

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))

# a: SST map, left
w = 60
h = w * (merc(float(g.lat_rho.max())) - merc(float(g.lat_rho.min()))) / (float(g.lon_rho.max()) - float(g.lon_rho.min()))
ax_a = axes_mm(fig, 12, 40, w, h)
pm = mesh(ax_a, g, sst, cmap=cmocean.cm.thermal, norm=norm_sst)
map_axes(ax_a, g)
ax_a.axhline(merc(SECTION_LAT), color=INK, lw=0.8, ls=(0, (3, 1.5)))
ax_a.text(float(g.lon_rho.min()) + 0.3, merc(SECTION_LAT) + 0.3, "b, c", fontsize=7, fontweight="bold",
          path_effects=HALO)
colorbar(fig, pm, (12, 40 - 13, w, 1.8), "SST (°C)")
panel_label(ax_a, "a", f"Sea surface temperature, {DATE} {HOUR}")

# b: full depth, right top
ax_b = axes_mm(fig, 86, FIG_H - 12 - 48, 86, 48)
pm = ax_b.pcolormesh(x, z, sec, cmap=cmocean.cm.thermal, norm=norm, shading="gouraud", rasterized=True)
section_axes(ax_b, g)
depth_axis(ax_b, float(np.nanmax(z[0])))
panel_label(ax_b, "b", f"Temperature along {lat_label(SECTION_LAT)}, full depth", x=-0.03)

# c: upper 300 m, right bottom
ax_c = axes_mm(fig, 86, 14, 86, 48)
ax_c.pcolormesh(x, z, sec, cmap=cmocean.cm.thermal, norm=norm, shading="gouraud", rasterized=True)
section_axes(ax_c, g)
ax_c.set_ylim(TOP, 0)
ax_c.set_ylabel("Depth (m)")
panel_label(ax_c, "c", f"Temperature along {lat_label(SECTION_LAT)}, upper {TOP:g} m", x=-0.03)
colorbar(fig, pm, (174, 14, 1.8, 48), "Temperature (°C)", orientation="vertical")

suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN}", left=14)
save(fig, f"run_temp_section_{DATE}.png")
print(f"section temp min {np.nanmin(sec):.2f}  max {np.nanmax(sec):.2f} °C;  max depth {np.nanmax(z):.0f} m")
