"""Figure: the atmosphere forcing file (ECMWF IFS, 3-hourly, 90 days).

Usage (moana_python environment):  python webpage_folder/fig_data_atm.py
Writes webpage_folder/figures/data_atm.png. Top row: maps on 2026-01-15 00:00 UTC (13:00 NZDT) of wind speed
with arrows, air temperature, pressure and downward shortwave. Bottom: domain-mean time series
of wind speed, Tair, swrad and rain over the 90 days, with the one-month run shaded.
"""
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr

from common import FRC, INK, MUTED, SERIES, map_axes, save

f = xr.open_dataset(FRC, decode_times=False)        # time = days since 2026-01-01
snap = f.sel(time=14.0)                              # 2026-01-15 00:00 UTC = 13:00 NZDT, so swrad is not zero
speed = np.hypot(f.Uwind, f.Vwind)

fig = plt.figure(figsize=(16, 9.5), constrained_layout=True)
top = fig.subfigures(2, 1, height_ratios=[1.25, 1])
maps = top[0].subplots(1, 4)
for ax, (field, cmap, unit, title) in zip(maps, [
    (speed.sel(time=14.0), "viridis", "m/s", "wind"),
    (snap.Tair, "plasma", "°C", "Tair"),
    (snap.Pair, "cividis", "mbar", "Pair"),
    (snap.swrad, "magma", "W/m²", "swrad"),
]):
    pc = ax.pcolormesh(f.lon, f.lat, field, cmap=cmap)
    top[0].colorbar(pc, ax=ax, label=unit, shrink=0.75)
    ax.set_title(f"{title}, 15 Jan 00 UTC")
    ax.set_facecolor("white")
    ax.set_aspect(1 / np.cos(np.radians(41)))
    ax.set_xlabel("longitude (°E)")
maps[0].quiver(f.lon[::4], f.lat[::4], snap.Uwind[::4, ::4], snap.Vwind[::4, ::4], color="white", scale=400, width=0.004)
maps[0].set_ylabel("latitude (°N)")

series = top[1].subplots(1, 4)
for ax, (field, colour, unit, title) in zip(series, [
    (speed, SERIES[0], "m/s", "wind speed"),
    (f.Tair, SERIES[1], "°C", "Tair"),
    (f.swrad, SERIES[3], "W/m²", "swrad"),
    (f.rain * 86400, SERIES[2], "mm/day", "rain"),
]):
    ax.axvspan(0, 31, color="#e9e9e2", zorder=0)
    ax.plot(f.time, field.mean(dim=("lat", "lon")), color=colour, linewidth=0.9)
    ax.set_title(f"domain-mean {title}")
    ax.set_xlabel("days since 2026-01-01")
    ax.set_ylabel(unit)
    ax.set_xlim(-1, 90)
series[0].text(15.5, series[0].get_ylim()[1], "one-month run", ha="center", va="top", fontsize=9, color=MUTED)
save(fig, "data_atm.png")
