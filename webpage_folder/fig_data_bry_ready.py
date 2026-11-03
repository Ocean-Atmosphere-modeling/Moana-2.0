"""Figure: the ROMS-ready boundary file as it is now (u, v on the south and north edges only).

Usage (moana_python environment):  python webpage_folder/fig_data_bry_ready.py
Writes webpage_folder/figures/data_bry_ready.png. Two rows (south, north), two columns:
  left   v section at 2026-01-01 00:00 on the s-levels (depth from the grid, zeta = 0)
  right  vbar through the run as time against longitude
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from common import BRY, GRID, LAND, save

g = xr.open_dataset(GRID)
b = xr.open_dataset(BRY, decode_times=False)     # bry_time stays in days since 2026-01-01
# depth of each s-level at the v points of the edge (Vtransform 2, zeta = 0)
h_v = 0.5 * (g.h.values[:-1] + g.h.values[1:])
hc, Cs, s = float(g.hc), g.Cs_r.values, g.s_rho.values
lon_v = 0.5 * (g.lon_rho.values[:-1] + g.lon_rho.values[1:])

fig, axes = plt.subplots(2, 2, figsize=(14, 8.5), constrained_layout=True, width_ratios=[1.2, 1])
for row, side, j in zip(axes, ["south", "north"], [0, -1]):
    z = h_v[j] * (hc * s[:, None] + h_v[j] * Cs[:, None]) / (hc + h_v[j])
    v = b[f"v_{side}"].sel(bry_time=0.0, method="nearest")
    ax = row[0]
    ax.set_facecolor(LAND)
    pc = ax.pcolormesh(np.broadcast_to(lon_v[j], z.shape), z, v.where(g.mask_v.values[j] == 1), cmap="RdBu_r", vmin=-0.6, vmax=0.6, shading="gouraud")
    fig.colorbar(pc, ax=ax, label="m/s", shrink=0.85)
    ax.set_title(f"{side}: v on 2026-01-01 00:00, {b.s_rho.size} s-levels")
    ax.set_xlabel("longitude (°E)")
    ax.set_ylabel("depth (m)")
    ax.set_ylim(-5500, 0)

    ax = row[1]
    vbar = b[f"vbar_{side}"].where(g.mask_v.values[j] == 1)
    pc = ax.pcolormesh(lon_v[j], b.bry_time, vbar, cmap="RdBu_r", vmin=-0.4, vmax=0.4, shading="nearest")
    fig.colorbar(pc, ax=ax, label="m/s", shrink=0.85)
    ax.set_title(f"{side}: vbar, all {b.bry_time.size} records")
    ax.set_xlabel("longitude (°E)")
    ax.set_ylabel("days since 2026-01-01")
    ax.axhline(31, color="k", linewidth=0.8, linestyle=":")
save(fig, "data_bry_ready.png")
