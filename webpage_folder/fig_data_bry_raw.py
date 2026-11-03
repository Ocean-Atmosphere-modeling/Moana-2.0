"""Figure: the raw CMEMS boundary strips through January, as time against distance along each edge.

Usage (moana_python environment):  python webpage_folder/fig_data_bry_raw.py
Writes webpage_folder/figures/data_bry_raw.png. One row per side (south, north, west, east),
three columns: surface thetao, surface so, zos. The row of the strip nearest the ROMS edge is
used. Gaps in time or along the edge would show as white.
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from common import GRID, RAW_JAN, save

g = xr.open_dataset(GRID)
EDGE = {  # side: (dimension of the strip to pick one row from, ROMS edge value, dimension along the edge)
    "south": ("latitude", float(g.lat_rho[0, 0]), "longitude"),
    "north": ("latitude", float(g.lat_rho[-1, 0]), "longitude"),
    "west": ("longitude", float(g.lon_rho[0, 0]), "latitude"),
    "east": ("longitude", float(g.lon_rho[0, -1]) - 360, "latitude"),   # east files are on -180..180
}
FIELDS = [("thetao", "viridis", "°C", "surface temperature"), ("so", "cividis", "PSU", "surface salinity"), ("zos", "RdBu_r", "m", "sea level")]

fig, axes = plt.subplots(4, 3, figsize=(15, 13), constrained_layout=True)
for row, (side, (across, edge_value, along)) in zip(axes, EDGE.items()):
    for ax, (var, cmap, unit, name) in zip(row, FIELDS):
        f = xr.open_dataset(RAW_JAN + f"{side}/{var}_{side}_raw_2025-12-31_2026-02-01.nc")[var]
        line = f.isel(elevation=-1).sel({across: edge_value}, method="nearest")
        kw = dict(vmin=-0.8, vmax=0.8) if var == "zos" else {}
        pc = ax.pcolormesh(line[along] % 360 if along == "longitude" else line[along], line.time, line, cmap=cmap, shading="nearest", **kw)
        fig.colorbar(pc, ax=ax, label=unit, shrink=0.85)
        ax.set_title(f"{side}: {name}  ({int(np.isnan(line.values).sum())} NaN cells)")
        ax.set_xlabel("longitude (°E)" if along == "longitude" else "latitude (°N)")
        ax.tick_params(axis="y", labelsize=8)
save(fig, "data_bry_raw.png")
