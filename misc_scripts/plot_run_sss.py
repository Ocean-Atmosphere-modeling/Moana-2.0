#!/usr/bin/env python
"""Sea surface salinity of the one-month test run on 2026-01-15 12:00.

Usage (moana_python environment):   python misc_scripts/plot_run_sss.py
Writes "post-processing figs/run_sss_2026-01-15.png".

Panels
  a  SSS (top s-level of salt) on 2026-01-15 12:00
  b  SSS change since the start of the run (2026-01-15 12:00 minus 2026-01-01 00:00)
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize, TwoSlopeNorm

from run_figs_common import (DATE, HOUR, RUN, WHEN, colorbar, load_grid, load_hour, map_axes, map_figure,
                             mesh, panel_label, save, suptitle)

g = load_grid()
ds, _ = load_hour()
sss = ds.salt.isel(ocean_time=0, s_rho=-1).values
sss0 = xr.open_dataset(RUN).salt.isel(ocean_time=0, s_rho=-1).values
ocean = g.mask_rho.values == 1

fig, axs, (w, h) = map_figure(2, g=g, left=14, gap=12)
lo, hi = np.nanpercentile(sss[ocean], [1, 99])
pm = mesh(axs[0], g, sss, cmap=cmocean.cm.haline, norm=Normalize(np.floor(lo * 10) / 10, np.ceil(hi * 10) / 10))
colorbar(fig, pm, (14, 26 - 13, w, 1.8), "SSS (g kg$^{-1}$)")

pm = mesh(axs[1], g, sss - sss0, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -0.3, 0.3))
colorbar(fig, pm, (14 + w + 12, 26 - 13, w, 1.8), "SSS change since 2026-01-01 (g kg$^{-1}$)", extend="both")

for k, ax in enumerate(axs):
    map_axes(ax, g, lat_labels=(k == 0))
panel_label(axs[0], "a", f"Sea surface salinity, {DATE} {HOUR}")
panel_label(axs[1], "b", "Change since the start of the run (day 14.5 minus day 0)")
suptitle(fig, f"Moana test run (Nikki_run, no rivers), hourly history file, {WHEN}", left=14)
save(fig, f"run_sss_{DATE}.png")
print(f"SSS ocean min {np.nanmin(sss[ocean]):.3f}  max {np.nanmax(sss[ocean]):.3f};  "
      f"change: min {np.nanmin((sss - sss0)[ocean]):.3f}  max {np.nanmax((sss - sss0)[ocean]):.3f}")
