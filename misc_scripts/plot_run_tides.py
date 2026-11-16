#!/usr/bin/env python
"""The tide in the currents of the one-month test run: Cook Strait on 2026-01-15.

Usage (moana_python environment):   python misc_scripts/plot_run_tides.py
Writes "post-processing figs/run_tides_2026-01-15.png".

The history file is hourly, so the semidiurnal tide is resolved. The depth-mean current through Cook
Strait reverses twice a day; the figure shows the reversal with hourly series and three maps.

Panels
  a  depth-mean northward velocity and sea level at a Cook Strait point, 2026-01-14 to 01-16 (hourly)
  b  depth-mean current (ubar_eastward, vbar_northward) at the hour of strongest southward flow on 01-15
  c  the same at the hour of strongest northward flow
  d  mean of the 24 hours of 2026-01-15: the current left when the tide is averaged out
"""
import cmocean
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize

from run_figs_common import (ACCENT, DATE, FIG_W, HALO, INK, INK2, MM, RUN, axes_mm, colorbar, load_grid, map_axes,
                             merc, mesh, panel_label, save, suptitle, tidy, vectors)

POINT = (174.6, -41.4)             # Cook Strait (lon, lat), as in webpage_folder/common.py
ZOOM_LON = (172.8, 176.4)
ZOOM_LAT = (-42.4, -40.2)
DAYS = ("2026-01-14", "2026-01-16T23:00")
FIG_H = 116

g = load_grid()
ds = xr.open_dataset(RUN)[["zeta", "ubar_eastward", "vbar_northward"]].sel(ocean_time=slice(*DAYS)).load()
ocean = g.mask_rho.values == 1

# the ocean point nearest to POINT
d = (g.lon_rho.values - POINT[0]) ** 2 + (g.lat_rho.values - POINT[1]) ** 2
d[~ocean] = np.inf
j, i = np.unravel_index(np.argmin(d), d.shape)
series = ds.isel(eta_rho=j, xi_rho=i)
day = ds.sel(ocean_time=DATE)
vbar_day = day.vbar_northward.isel(eta_rho=j, xi_rho=i).values
t_south = day.ocean_time.values[np.argmin(vbar_day)]
t_north = day.ocean_time.values[np.argmax(vbar_day)]
daily_mean = day.mean("ocean_time")

fig = plt.figure(figsize=(FIG_W * MM, FIG_H * MM))

# a: time series
ax_a = axes_mm(fig, 14, FIG_H - 12 - 30, 154, 30)
ax_a.plot(series.ocean_time, series.vbar_northward, color="#2a78d6", lw=1.0, label="depth-mean northward velocity")
ax_a.axhline(0, color=INK2, lw=0.5)
ax_a.set_ylabel("Velocity (m s$^{-1}$)")
ax_z = ax_a.twinx()
ax_z.plot(series.ocean_time, series.zeta, color=ACCENT, lw=1.0, label="sea level")
ax_z.set_ylabel("Sea level (m)", color=ACCENT)
ax_z.tick_params(axis="y", colors=ACCENT)
ax_z.spines["top"].set_visible(False)
for t, letter in ((t_south, "b"), (t_north, "c")):
    ax_a.axvline(t, color=INK, lw=0.6, ls=(0, (3, 1.5)))
    ax_a.text(t, 1.02, letter, transform=ax_a.get_xaxis_transform(), fontsize=7, fontweight="bold", ha="center")
ax_a.axvspan(np.datetime64(DATE), np.datetime64(DATE) + np.timedelta64(1, "D"), color=INK, alpha=0.06, lw=0, label="d: 24-h mean")
ax_a.xaxis.set_major_locator(mdates.HourLocator(byhour=(0, 12)))
ax_a.xaxis.set_major_formatter(mdates.DateFormatter("%d Jan\n%H:%M"))
ax_a.set_xlim(series.ocean_time.values[0], series.ocean_time.values[-1])
tidy(ax_a)
h1, l1 = ax_a.get_legend_handles_labels()
h2, l2 = ax_z.get_legend_handles_labels()
ax_a.legend(h1 + h2, l1 + l2, loc="lower left", ncol=3, frameon=True, framealpha=0.9, edgecolor="none")
panel_label(ax_a, "a", f"Cook Strait ({POINT[0]:g}°E, {abs(POINT[1]):g}°S, h = {g.h.values[j, i]:.0f} m), hourly", x=-0.03)

# b, c, d: maps of the depth-mean current
w = 47
h = w * (merc(ZOOM_LAT[1]) - merc(ZOOM_LAT[0])) / (ZOOM_LON[1] - ZOOM_LON[0])
norm = Normalize(0, 1.0)
snaps = ((day.sel(ocean_time=t_south), "b", f"Strongest southward flow, {np.datetime_as_string(t_south, 'm')[11:]}"),
         (day.sel(ocean_time=t_north), "c", f"Strongest northward flow, {np.datetime_as_string(t_north, 'm')[11:]}"),
         (daily_mean, "d", f"Mean of the 24 hours of {DATE}"))
for k, (snap, letter, title) in enumerate(snaps):
    ax = axes_mm(fig, 14 + k * (w + 5), 14, w, h)
    u, v = snap.ubar_eastward.values, snap.vbar_northward.values
    pm = mesh(ax, g, np.hypot(u, v), cmap=cmocean.cm.speed, norm=norm)
    vectors(ax, g, u, v, every=3, scale=10, key=0.5, key_pos=(0.80, 0.08))
    ax.plot(POINT[0], merc(POINT[1]), "o", ms=3, mfc="white", mec=INK, mew=0.6, zorder=6)
    map_axes(ax, g, lon=ZOOM_LON, lat=ZOOM_LAT, lat_labels=(k == 0))
    panel_label(ax, letter, title, x=-0.04)
colorbar(fig, pm, (14 + 2 * (w + 5) + w + 2, 14, 1.8, h), "Depth-mean current (m s$^{-1}$)", orientation="vertical",
         extend="max")

suptitle(fig, "Moana test run (Nikki_run, no rivers), hourly history file: the tide in the depth-mean current", left=14)
save(fig, f"run_tides_{DATE}.png")
print(f"point ({j}, {i}); vbar on {DATE}: min {vbar_day.min():.2f} at {t_south}, max {vbar_day.max():.2f} at {t_north}; "
      f"sea level range {series.zeta.min().item():.2f} to {series.zeta.max().item():.2f} m")
