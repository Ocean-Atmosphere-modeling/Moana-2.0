#!/usr/bin/env python
"""Sea surface temperature of the one-month test run on 2026-01-15 12:00.

Usage (moana_python environment):   python misc_scripts/plot_run_sst.py
Writes "post-processing figs/run_sst_2026-01-15.png".

Panels
  a  SST (top s-level of temp) on 2026-01-15 12:00
  b  SST change since the start of the run (2026-01-15 12:00 minus 2026-01-01 00:00)
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize, TwoSlopeNorm

from run_figs_common import (DATE, HOUR, RUN, WHEN, colorbar, load_grid, load_hour, map_axes, map_figure,
                             mesh, panel_label, save, suptitle)

g = load_grid()
ds, _ = load_hour()
sst = ds.temp.isel(ocean_time=0, s_rho=-1).values
sst0 = xr.open_dataset(RUN).temp.isel(ocean_time=0, s_rho=-1).values      # start of the run
ocean = g.mask_rho.values == 1

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12)
lo, hi = np.floor(np.nanpercentile(sst[ocean], 1)), np.ceil(np.nanpercentile(sst[ocean], 99))
pm = mesh(axs[0], g, sst, cmap=cmocean.cm.thermal, norm=Normalize(lo, hi))
colorbar(fig, pm, (14, 26 - 13, w, 1.8), "SST (°C)")

pm = mesh(axs[1], g, sst - sst0, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -3, 3))
colorbar(fig, pm, (14 + w + 12, 26 - 13, w, 1.8), "SST change since 2026-01-01 (°C)", extend="both")

for k, ax in enumerate(axs):
    map_axes(ax, g, lat_labels=(k == 0))
panel_label(axs[0], "a", f"Sea surface temperature, {DATE} {HOUR}")
panel_label(axs[1], "b", "Change since the start of the run (day 14.5 minus day 0)")
suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN}", left=14)
save(fig, f"run_sst_{DATE}.png")
print(f"SST ocean min {np.nanmin(sst[ocean]):.2f}  max {np.nanmax(sst[ocean]):.2f} °C;  "
      f"change: min {np.nanmin((sst - sst0)[ocean]):.2f}  max {np.nanmax((sst - sst0)[ocean]):.2f} °C")
