"""Figure: the ROMS-ready initial condition on 2026-01-01.

Usage (moana_python environment):  python webpage_folder/fig_data_ic.py
Writes webpage_folder/figures/data_ic.png. Four maps:
  surface temp, surface salt, surface speed (from the u and v IC files), and the CMEMS sea level
  zos at 2026-01-01 00:00 (raw file: there is no zeta IC file yet).
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from common import GRID, IC_DIR, map_axes, save

g = xr.open_dataset(GRID)
water = g.mask_rho == 1
ic = {v: xr.open_dataset(IC_DIR + f"roms_ready/ic_{v}_2026-01-01.nc")[v].isel(ocean_time=0, s_rho=-1) for v in ["temp", "salt", "u", "v"]}
zos = xr.open_dataset(IC_DIR + "ic_zos_raw_2026-01-01.nc").zos.isel(time=0, elevation=0)

# u and v to rho points for the speed map
u = 0.5 * (ic["u"].values[:, :-1] + ic["u"].values[:, 1:])
v = 0.5 * (ic["v"].values[:-1, :] + ic["v"].values[1:, :])
speed = np.full(g.h.shape, np.nan)
speed[1:-1, 1:-1] = np.hypot(u[1:-1, :], v[:, 1:-1])

fig, axes = plt.subplots(2, 2, figsize=(12, 11), constrained_layout=True)
panels = [
    (ic["temp"].where(water), "viridis", "°C", "Surface temperature, s-level 50"),
    (ic["salt"].where(water), "cividis", "PSU", "Surface salinity, s-level 50"),
    (xr.DataArray(speed).where(water.values), "magma", "m/s", "Surface speed from the u and v files"),
    (zos, "RdBu_r", "m", "CMEMS sea level zos (raw, no ROMS zeta file yet)"),
]
for ax, (field, cmap, unit, title) in zip(axes.flat, panels):
    if field is zos:
        pc = ax.pcolormesh(zos.longitude, zos.latitude, zos, cmap=cmap, vmin=-0.8, vmax=0.8)
    else:
        pc = ax.pcolormesh(g.lon_rho, g.lat_rho, field, cmap=cmap)
    fig.colorbar(pc, ax=ax, label=unit, shrink=0.8)
    ax.set_title(title)
    map_axes(ax)
save(fig, "data_ic.png")
