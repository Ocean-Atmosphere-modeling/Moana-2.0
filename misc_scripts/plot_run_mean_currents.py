#!/usr/bin/env python
"""January 2026 mean surface current of the one-month test run, to look at the East Auckland Current.

Usage (moana_python environment):   python misc_scripts/plot_run_mean_currents.py
Writes "post-processing figs/run_mean_currents_2026-01.png".

The mean is the average of the 31 daily means in moana_avg.nc (2026-01-01 to 01-31). The averages
file has the grid-aligned u and v, so they are moved to rho-points and rotated with the grid angle
to east and north components.

Panels
  a  mean surface speed, arrows every 12 cells (about 60 km), mean sea level contours every 0.1 m
  b  zoom on the northeast North Island (box in a): North Cape, the East Auckland Current along the
     shelf edge, the North Cape and East Cape eddies and the East Cape Current; arrows every 4 cells
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle

from run_figs_common import (HALO, INK, colorbar, load_grid, map_axes, map_figure, merc, mesh,
                             panel_label, save, suptitle, vectors)

AVG = "/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_avg.nc"   # daily averages
ZOOM_LON = (171.5, 180.0)
ZOOM_LAT = (-39.5, -33.5)


def u_to_rho(u):
    """u-point field (eta_rho, xi_u) averaged onto rho-points (eta_rho, xi_rho); edges copy the neighbour."""
    r = np.empty((u.shape[0], u.shape[1] + 1))
    r[:, 1:-1] = 0.5 * (u[:, :-1] + u[:, 1:])
    r[:, 0], r[:, -1] = u[:, 0], u[:, -1]
    return r


def v_to_rho(v):
    """v-point field (eta_v, xi_rho) averaged onto rho-points (eta_rho, xi_rho)."""
    r = np.empty((v.shape[0] + 1, v.shape[1]))
    r[1:-1, :] = 0.5 * (v[:-1, :] + v[1:, :])
    r[0, :], r[-1, :] = v[0, :], v[-1, :]
    return r


g = load_grid()
ocean = g.mask_rho.values == 1
angle = g.angle.values

avg = xr.open_dataset(AVG)
u = u_to_rho(avg.u.isel(s_rho=-1).mean("ocean_time").values)
v = v_to_rho(avg.v.isel(s_rho=-1).mean("ocean_time").values)
zeta = avg.zeta.mean("ocean_time").values
ndays = avg.ocean_time.size
u_east = u * np.cos(angle) - v * np.sin(angle)
v_north = u * np.sin(angle) + v * np.cos(angle)
speed = np.hypot(u_east, v_north)

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12)
norm = Normalize(0, 0.6)
for ax in axs:
    pm = mesh(ax, g, speed, cmap=cmocean.cm.speed, norm=norm)

# a: whole domain, mean sea level contours
ax = axs[0]
cs = ax.contour(g.lon_rho, merc(g.lat_rho), np.where(ocean, zeta, np.nan),
                levels=np.arange(-1.0, 1.01, 0.1), colors=INK, linewidths=0.3)
ax.clabel(cs, fontsize=4.5, fmt=lambda z: f"{z:.1f}")
vectors(ax, g, u_east, v_north, every=12, scale=8, key=0.3)
ax.text(0.02, 0.02, "contours: mean sea level, 0.1 m (dashed < 0)", transform=ax.transAxes,
        fontsize=5.5, color=INK, path_effects=HALO)
ax.add_patch(Rectangle((ZOOM_LON[0], merc(ZOOM_LAT[0])), ZOOM_LON[1] - ZOOM_LON[0],
                       merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0]), fc="none", ec=INK, lw=0.8, zorder=5))
ax.text(ZOOM_LON[0] - 0.3, merc(ZOOM_LAT[1]), "b", fontsize=7, fontweight="bold", ha="right", va="top",
        path_effects=HALO)
map_axes(ax, g)

# b: zoom on the East Auckland Current
ax = axs[1]
cs = ax.contour(g.lon_rho, merc(g.lat_rho), np.where(ocean, zeta, np.nan),
                levels=np.arange(-1.0, 1.01, 0.05), colors=INK, linewidths=0.25, alpha=0.7)
vectors(ax, g, u_east, v_north, every=4, scale=6, key=0.3)
ax.text(0.02, 0.02, "contours: mean sea level, 0.05 m", transform=ax.transAxes,
        fontsize=5.5, color=INK, path_effects=HALO)
map_axes(ax, g, lon=ZOOM_LON, lat=ZOOM_LAT, lat_labels=True)

for k, ax in enumerate(axs):
    colorbar(fig, pm, (14 + k * (w + 12), 26 - 13, w, 1.8), "January mean surface current (m s$^{-1}$)",
             extend="max")
panel_label(axs[0], "a", f"Mean surface current and sea level, January 2026 ({ndays} daily means)")
panel_label(axs[1], "b", "East Auckland Current and the East Cape")
suptitle(fig, "Moana test run (Nikki_run, no rivers), daily averages file, 2026-01-01 to 01-31", left=14)
save(fig, "run_mean_currents_2026-01.png")
print(f"mean surface speed max {np.nanmax(speed[ocean]):.2f} m/s;  mean sea level min "
      f"{np.nanmin(zeta[ocean]):.2f} max {np.nanmax(zeta[ocean]):.2f} m")
