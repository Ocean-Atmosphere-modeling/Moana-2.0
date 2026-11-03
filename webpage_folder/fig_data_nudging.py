"""Figure: the nudging coefficient file.

Usage (moana_python environment):  python webpage_folder/fig_data_nudging.py
Writes webpage_folder/figures/data_nudging.png. Left: temp_NudgeCoef on the top s-level (1/day at
the open edges, 0 inside). Right: the coefficient along one row (42°S) and one column (175°E),
in km from the west and south edges, to read the width of the band.
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from common import GRID, NUDGE, SERIES, map_axes, save

g = xr.open_dataset(GRID)
n = xr.open_dataset(NUDGE)
top = n.temp_NudgeCoef.isel(s_rho=-1)
same = bool((n.temp_NudgeCoef == n.salt_NudgeCoef).all() and (n.temp_NudgeCoef == n.tracer_NudgeCoef).all())
j = int(abs(g.lat_rho[:, 0] + 42).argmin())            # row nearest 42°S
i = int(abs(g.lon_rho[0, :] - 175).argmin())           # column nearest 175°E
km_x = np.cumsum(1 / g.pm.values[j, :]) / 1000
km_y = np.cumsum(1 / g.pn.values[:, i]) / 1000

fig, (ax, bx) = plt.subplots(1, 2, figsize=(14, 6), constrained_layout=True, width_ratios=[1, 1.1])
pc = ax.pcolormesh(g.lon_rho, g.lat_rho, top.where(g.mask_rho == 1), cmap="magma_r", vmin=0, vmax=1)
fig.colorbar(pc, ax=ax, label="1/day", shrink=0.8)
ax.axhline(float(g.lat_rho[j, 0]), color=SERIES[0], linewidth=1)
ax.axvline(float(g.lon_rho[0, i]), color=SERIES[1], linewidth=1)
ax.set_title("temp_NudgeCoef, top s-level" + (" (salt and tracer identical)" if same else ""))
map_axes(ax)

bx.plot(km_x, top.values[j, :], color=SERIES[0], label="along 42°S, km from the west edge")
bx.plot(km_y, top.values[:, i], color=SERIES[1], label="along 175°E, km from the south edge")
bx.set_xlim(0, 500)
bx.set_xlabel("distance from the edge (km)")
bx.set_ylabel("nudging coefficient (1/day)")
bx.set_title("Width of the nudging band")
bx.legend()
save(fig, "data_nudging.png")
