"""Paths, forecast days and helpers shared by the forecast figure scripts (misc_scripts/plot_forecast_*.py).

The forecast run (Nikki_run) starts cold on 2026-11-01 00:00 UTC and ends on 2026-11-15 00:00 UTC.
The forecast days are 10 to 14 November; 1 to 9 November is the spin-up. All times are UTC.

Files used
  AVG  moana_avg.nc  14 daily means (00:00 to 24:00 UTC), grid-aligned u and v on the u- and v-points
  QCK  moana_qck.nc  hourly surface fields (zeta, temp_sur, Uwind, Vwind, shflux, ...)

Style and map helpers come from run_figs_common.py.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr

from run_figs_common import FIG_W, INK, MM, axes_mm, colorbar, map_axes, merc, set_lon_ticks

RUN_DIR = Path("/projects/f_omg_1/moa/moana/Nikki_run")
AVG = RUN_DIR / "moana_avg.nc"
QCK = RUN_DIR / "moana_qck.nc"
HIS = RUN_DIR / "moana_his.nc"                         # hourly history, 3-D fields, u_eastward and v_northward on rho-points
DAYS = ["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-14"]      # forecast days
DAY_BEFORE = "2026-11-09"                                                          # last spin-up day
RUN_NAME = "Moana forecast run (cold start 2026-11-01, no rivers)"


def day_label(day):
    """'2026-11-10' -> 'Tue 10 Nov'."""
    return pd.Timestamp(day).strftime("%a %d %b")


def daily_mean(day):
    """The daily mean of one day (00:00 to 24:00 UTC) from the averages file."""
    return xr.open_dataset(AVG).sel(ocean_time=day).isel(ocean_time=0)


def surface_current(avg_day, g):
    """Surface current of one daily mean as (east, north) components on rho-points.

    u and v in the averages file are grid-aligned on the u- and v-points: average them onto
    rho-points (edges copy the neighbour), then rotate with the grid angle.
    """
    u = avg_day.u.isel(s_rho=-1).fillna(0).values          # land is NaN in the file
    v = avg_day.v.isel(s_rho=-1).fillna(0).values
    u_rho = np.empty(g.mask_rho.shape)
    u_rho[:, 1:-1] = 0.5 * (u[:, :-1] + u[:, 1:])
    u_rho[:, 0], u_rho[:, -1] = u[:, 0], u[:, -1]
    v_rho = np.empty(g.mask_rho.shape)
    v_rho[1:-1, :] = 0.5 * (v[:-1, :] + v[1:, :])
    v_rho[0, :], v_rho[-1, :] = v[0, :], v[-1, :]
    angle = g.angle.values
    return u_rho * np.cos(angle) - v_rho * np.sin(angle), u_rho * np.sin(angle) + v_rho * np.cos(angle)


def map_rows(g, nrows, left=12, right=17, gap=3, bottom=8, row_gap=13, top=15):
    """`nrows` rows of small full-domain maps, one column per forecast day.

    Returns fig and rows, where rows[r][k] is the axes of row r and day k.
    """
    ncols = len(DAYS)
    lon = (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = (float(g.lat_rho.min()), float(g.lat_rho.max()))
    w = (FIG_W - left - right - (ncols - 1) * gap) / ncols
    h = w * (merc(lat[1]) - merc(lat[0])) / (lon[1] - lon[0])
    fig = plt.figure(figsize=(FIG_W * MM, (bottom + nrows * h + (nrows - 1) * row_gap + top) * MM))
    rows = []
    for r in range(nrows):
        y = bottom + (nrows - 1 - r) * (h + row_gap)
        rows.append([axes_mm(fig, left + k * (w + gap), y, w, h) for k in range(ncols)])
    return fig, rows


def finish_row(fig, g, axs, mappable, heading, cbar_label, **cbar_kw):
    """Frames, day titles, a heading above the row and one colour bar on its right."""
    for k, (ax, day) in enumerate(zip(axs, DAYS)):
        map_axes(ax, g, lat_labels=(k == 0))
        set_lon_ticks(ax, [165, 175])
        ax.set_title(day_label(day), fontsize=6.5, pad=2)
    axs[0].text(0, 1.15, heading, transform=axs[0].transAxes, fontsize=7, fontweight="bold", va="bottom")
    fig_w, fig_h = fig.get_size_inches() / MM
    box = axs[-1].get_position()
    colorbar(fig, mappable, (box.x1 * fig_w + 2.5, box.y0 * fig_h, 1.8, box.height * fig_h), cbar_label,
             orientation="vertical", **cbar_kw)


def arrows(ax, g, u, v, every, scale, key=None, unit="m s$^{-1}$"):
    """Arrows of (u east, v north) every `every` cells for the small maps.

    key: length of the key arrow, drawn above the panel on the right; give it for the last day only.
    """
    sl = np.s_[every // 2::every, every // 2::every]
    ocean = g.mask_rho.values[sl] == 1
    q = ax.quiver(g.lon_rho.values[sl][ocean], merc(g.lat_rho.values[sl])[ocean], u[sl][ocean], v[sl][ocean],
                  scale=scale, scale_units="width", width=0.006, headwidth=3.5, headlength=4, color=INK, zorder=4)
    if key:
        ax.quiverkey(q, 0.50, 1.20, key, f"{key:g} {unit}", labelpos="E", coordinates="axes",
                     fontproperties={"size": 6}, labelsep=0.03)


# ------------------------------------------------- satellite SST (OSTIA) ---

OSTIA = Path("/projects/f_omg_1/moa/moana/validation/sst/ostia_2026-11-01_2026-11-14.nc")   # scripts/download_sst_obs.py
RUN_DAYS = [f"2026-11-{d:02d}" for d in range(1, 15)]                                      # all 14 days of the run


def ostia_on_grid(g):
    """OSTIA daily SST (°C) of the 14 run days on the model rho-points, as (day, eta_rho, xi_rho).

    OSTIA is the foundation SST on a 0.05 degree grid with longitude 160 to 185, so the model
    longitude is taken in 0 to 360. Only open sea is used (mask 1); land and lakes become NaN.
    """
    ds = xr.open_dataset(OSTIA)
    sst = (ds.analysed_sst - 273.15).where(ds["mask"] == 1)
    return sst.interp(longitude=g.lon_rho % 360, latitude=g.lat_rho).values


def model_sst():
    """Model daily-mean SST (°C, top s-level) of the 14 run days, as (day, eta_rho, xi_rho)."""
    return xr.open_dataset(AVG).temp.isel(s_rho=-1).values
