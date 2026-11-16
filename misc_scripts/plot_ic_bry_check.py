#!/usr/bin/env python3
"""
Quick check of the initial condition and boundary files of the Oct-Nov 2026 forecast run.

  python misc_scripts/plot_ic_bry_check.py

Prints the time range of every file and saves one figure:
  top row:    surface temp, surface salt, zeta and surface speed of the initial condition
  bottom row: boundary temp at the run start on the four sides (depth level against position)
"""
import numpy as np
import xarray as xr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA = "/projects/f_omg_1/moa/moana/oceanum_input"
GRID = "/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc"
IC = f"{DATA}/initial_cond/roms_ready/ic_2026-11-01.nc"
BRY = f"{DATA}/boundary_cond/roms-ready_nov26"
RUN_START, RUN_END = np.datetime64("2026-11-01"), np.datetime64("2026-11-15")
FIG = "pre-processing figs/ic_bry_check_2026-11-01.png"

# 1. Time ranges
ic = xr.open_dataset(IC)
print(f"ic:       {ic.ocean_time.values[0]}")
for abbr in ["zeta", "uv", "temp", "salt"]:
    b = xr.open_dataset(f"{BRY}/bry_{abbr}.nc")
    t = b[f"{abbr}_time"].values
    ok = t[0] <= RUN_START and t[-1] >= RUN_END
    names = [v for v in b.data_vars]
    nans = sum(int(b[v].isnull().sum()) for v in names)
    print(f"bry_{abbr:5s} {t[0]} to {t[-1]}, {len(t)} records, covers run: {ok}, NaN count: {nans}")

# 2. Figure
g = xr.open_dataset(GRID)
lon, lat = g.lon_rho.values % 360, g.lat_rho.values
land = g.mask_rho.values == 0
ic = ic.isel(ocean_time=0)
u = ic.u.isel(s_rho=-1).values                     # surface u on u-points
v = ic.v.isel(s_rho=-1).values                     # surface v on v-points
speed = np.full(lon.shape, np.nan)
speed[1:-1, 1:-1] = np.hypot(0.5 * (u[1:-1, :-1] + u[1:-1, 1:]), 0.5 * (v[:-1, 1:-1] + v[1:, 1:-1]))

fig, axes = plt.subplots(2, 4, figsize=(20, 10))
panels = [("surface temp (C)", ic.temp.isel(s_rho=-1).values, "turbo"),
          ("surface salt", ic.salt.isel(s_rho=-1).values, "viridis"),
          ("zeta (m)", ic.zeta.values, "RdBu_r"),
          ("surface speed (m/s)", speed, "magma")]
for ax, (title, field, cmap) in zip(axes[0], panels):
    field = np.where(land, np.nan, field)
    lo, hi = np.nanpercentile(field, [1, 99])
    m = ax.pcolormesh(lon, lat, field, cmap=cmap, vmin=lo, vmax=hi, shading="auto")
    fig.colorbar(m, ax=ax)
    ax.set_title(f"IC {title}\nmin {np.nanmin(field):.2f}, max {np.nanmax(field):.2f}")

bt = xr.open_dataset(f"{BRY}/bry_temp.nc").sel(temp_time=RUN_START)
for ax, side in zip(axes[1], ["south", "north", "west", "east"]):
    field = bt[f"temp_{side}"].values
    m = ax.pcolormesh(field, cmap="turbo", vmin=0, vmax=22)
    fig.colorbar(m, ax=ax)
    ax.set_title(f"bry temp {side}, 2026-11-01\nmin {field.min():.2f}, max {field.max():.2f}")
    ax.set_xlabel("grid index along the boundary")
    ax.set_ylabel("s level (50 = surface)")

fig.suptitle("Initial condition and boundary check, run start 2026-11-01")
fig.tight_layout()
fig.savefig(FIG, dpi=110)
print(f"Wrote {FIG}")
