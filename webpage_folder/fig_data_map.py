"""Figure: the ROMS grid and the boxes of every input file on one map.

Usage (moana_python environment):  python webpage_folder/fig_data_map.py
Writes webpage_folder/figures/data_map.png. One map:
  ROMS depth h (water only), the grid edge (black), the atmosphere forcing box (orange),
  the IC / climatology box (blue), and the four raw boundary strips (magenta).
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.patches import Rectangle

from common import FRC, GRID, IC_DIR, INK, MARK, RAW_JAN, SERIES, map_axes, save

g = xr.open_dataset(GRID)
frc = xr.open_dataset(FRC, decode_times=False)
ic = xr.open_dataset(IC_DIR + "ic_thetao_raw_2026-01-01.nc")


def box(ax, lon, lat, color, label, lw=1.8, ls="-"):
    """Rectangle from the min and max of a lon and a lat axis."""
    lon, lat = np.asarray(lon) % 360, np.asarray(lat)
    ax.add_patch(Rectangle((lon.min(), lat.min()), np.ptp(lon), np.ptp(lat),
                           fill=False, edgecolor=color, linewidth=lw, linestyle=ls, label=label))


fig, ax = plt.subplots(figsize=(9, 8.5), constrained_layout=True)
pc = ax.pcolormesh(g.lon_rho, g.lat_rho, g.h.where(g.mask_rho == 1), cmap="Blues", vmin=0, vmax=6000)
fig.colorbar(pc, ax=ax, label="ROMS depth h (m)", shrink=0.7)

box(ax, g.lon_rho, g.lat_rho, INK, "ROMS grid 467 × 397", lw=2.2)
box(ax, frc.lon, frc.lat, SERIES[1], "atmosphere forcing (IFS 0.25°)", ls="--")
box(ax, ic.longitude, ic.latitude, SERIES[0], "initial condition (CMEMS 1/12°)", ls=":")
for k, side in enumerate(["south", "north", "west", "east"]):
    s = xr.open_dataset(RAW_JAN + f"{side}/thetao_{side}_raw_2025-12-31_2026-02-01.nc")
    box(ax, s.longitude, s.latitude, MARK, "boundary strips (CMEMS 1/12°)" if k == 0 else None, lw=1.4)

ax.set_xlim(159.5, 186.5)
ax.set_ylim(-53.5, -29.5)
ax.legend(loc="upper left", fontsize=9, framealpha=0.95)
ax.set_title("Where every input file sits around the Moana grid")
map_axes(ax)
save(fig, "data_map.png")
