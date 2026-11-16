#!/usr/bin/env python
"""Buoyancy frequency N² of the one-month test run on 2026-01-15 12:00, along 40°S, from xroms.

Usage (moana_python environment):   python misc_scripts/plot_run_n2_section.py
Writes "post-processing figs/run_n2_section_2026-01-15.png".

ds.xroms.N2 = -(g / rho0) d(rho)/dz on the w-levels, with rho from ds.xroms.rho (temp, salt, z_rho).
The top and bottom w-levels are NaN (xroms sboundary="fill"). The colour is log10(N²) in s⁻².

Panels
  a  log10 N² along 40°S, full depth (square-root depth axis); depth is the file's z_w at this hour
  b  the same section, upper 300 m
  c  N² profiles in the upper 500 m at three longitudes on the section (dotted lines in a and b)
"""
import cmocean
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import Normalize

from run_figs_common import (ACCENT, DATE, FIG_W, HOUR, INK, INK2, MM, SECTION_LAT, WHEN, axes_mm, colorbar,
                             depth_axis, lat_label, load_grid, load_hour, panel_label, save, section_axes,
                             section_row, suptitle, tidy)

TOP = 300.0                        # m, depth of the zoom panel
PROFILE_LONS = (165.0, 172.5, 180.0)   # Tasman Sea, off the west coast, Pacific
PROFILE_COLOURS = ("#2a78d6", "#eb6834", "#1baf7a")
FIG_H = 150

g = load_grid()
ds, _ = load_hour()
j = section_row(ds, SECTION_LAT)
n2 = ds.xroms.N2.isel(ocean_time=0).values                     # (s_w, eta_rho, xi_rho)
ocean = g.mask_rho.values == 1
sec = np.where(ocean[j], n2[:, j, :], np.nan)                   # (s_w, xi)
z = -ds.z_w.isel(ocean_time=0, eta_rho=j).values                # depth, m, positive down
lon = g.lon_rho.values[j]
x = np.broadcast_to(lon, z.shape)
logn2 = np.log10(np.clip(sec, 1e-8, None))
norm = Normalize(-5.5, -3)

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))
ax_a = axes_mm(fig, 14, FIG_H - 12 - 48, 108, 48)
ax_b = axes_mm(fig, 14, 14, 108, 48)
for ax in (ax_a, ax_b):
    pm = ax.pcolormesh(x[1:-1], z[1:-1], logn2[1:-1], cmap=cmocean.cm.dense, norm=norm, shading="gouraud",
                       rasterized=True)
    section_axes(ax, g)
    for lon_p, c in zip(PROFILE_LONS, PROFILE_COLOURS):
        ax.axvline(lon_p, color=c, lw=0.8, ls=(0, (1, 1.5)))
depth_axis(ax_a, float(np.nanmax(z[0])))
ax_b.set_ylim(TOP, 0)
ax_b.set_ylabel("Depth (m)")
colorbar(fig, pm, (124, 14, 1.8, 48), "log$_{10}$ N² (s$^{-2}$)", orientation="vertical", extend="both")
panel_label(ax_a, "a", f"Buoyancy frequency N² along {lat_label(SECTION_LAT)}, full depth", x=-0.03)
panel_label(ax_b, "b", f"N² along {lat_label(SECTION_LAT)}, upper {TOP:g} m", x=-0.03)

# c: profiles
ax_c = axes_mm(fig, 148, 14, 26, 110)
for lon_p, c in zip(PROFILE_LONS, PROFILE_COLOURS):
    i = int(np.argmin(np.abs(lon - lon_p)))
    ax_c.plot(sec[1:-1, i] * 1e4, z[1:-1, i], color=c, lw=1.0, label=f"{lon_p:g}°E, h = {g.h.values[j, i]:.0f} m")
ax_c.set_ylim(500, 0)
ax_c.set_xlim(left=0)
ax_c.set_xlabel("N² (10$^{-4}$ s$^{-2}$)")
ax_c.set_ylabel("Depth (m)")
ax_c.legend(frameon=False, loc="lower right")
tidy(ax_c)
panel_label(ax_c, "c", "N² profiles, upper 500 m", x=-0.1)

suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN};  N² from xroms (rho from temp, salt)",
         left=14)
save(fig, f"run_n2_section_{DATE}.png")
print(f"N² on the section: min {np.nanmin(sec):.2e}  max {np.nanmax(sec):.2e} s⁻²")
