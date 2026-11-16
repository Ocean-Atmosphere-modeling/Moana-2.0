#!/usr/bin/env python
"""January 2026 mean sea level of the one-month test run, with the mean surface current as arrows.

Usage (moana_python environment):   python misc_scripts/plot_run_mean_ssh.py
Writes "post-processing figs/run_mean_ssh_2026-01.png".

Same layout and data as plot_run_mean_currents.py (31 daily means in moana_avg.nc), but the colour
is the mean sea level (zeta) instead of the speed, so the eddies of the East Auckland Current show
as closed highs and lows.

Panels
  a  mean sea level (diverging scale about 0), contours every 0.1 m, arrows every 12 cells (about 60 km)
  b  zoom on the northeast North Island (box in a) on its own 0.2 to 0.7 m scale, contours every 0.05 m,
     arrows every 4 cells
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

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12)
pm_a = mesh(axs[0], g, zeta, cmap=cmocean.cm.balance, norm=Normalize(-0.6, 0.6))   # diverging about 0
pm_b = mesh(axs[1], g, zeta, cmap=cmocean.cm.dense, norm=Normalize(0.2, 0.7))      # zoom spans 0.2 to 0.7 m

# a: whole domain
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
                levels=np.arange(-1.0, 1.01, 0.05), colors=INK, linewidths=0.25)
ax.clabel(cs, fontsize=4.5, fmt=lambda z: f"{z:.2f}")
vectors(ax, g, u_east, v_north, every=4, scale=6, key=0.3)
ax.text(0.02, 0.02, "contours: mean sea level, 0.05 m", transform=ax.transAxes,
        fontsize=5.5, color=INK, path_effects=HALO)
map_axes(ax, g, lon=ZOOM_LON, lat=ZOOM_LAT, lat_labels=True)

colorbar(fig, pm_a, (14, 26 - 13, w, 1.8), "January mean sea level (m)", extend="both")
colorbar(fig, pm_b, (14 + w + 12, 26 - 13, w, 1.8), "January mean sea level (m)", extend="both")
panel_label(axs[0], "a", f"Mean sea level and surface current, January 2026 ({ndays} daily means)")
panel_label(axs[1], "b", "East Auckland Current and the East Cape")
suptitle(fig, "Moana test run (Nikki_run, no rivers), daily averages file, 2026-01-01 to 01-31", left=14)
save(fig, "run_mean_ssh_2026-01.png")
print(f"mean sea level min {np.nanmin(zeta[ocean]):.2f} max {np.nanmax(zeta[ocean]):.2f} m")
