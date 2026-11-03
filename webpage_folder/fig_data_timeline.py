"""Figure: time covered by every input file against the run window.

Usage (moana_python environment):  python webpage_folder/fig_data_timeline.py
Writes webpage_folder/figures/data_timeline.png. One bar per file (or per group of files),
from the first to the last record. Grey band = the one-month run (2026-01-01 to 2026-02-01).
Hatched bar = file not on disk yet. Times are read from the files, not typed in.
"""
import glob

import matplotlib.pyplot as plt
import pandas as pd
import xarray as xr

from common import BRY, FRC, IC_DIR, INK, MARK, MUTED, RAW_BRY, RAW_JAN, SERIES, save

REF = pd.Timestamp("2026-01-01")
RUN = (REF, pd.Timestamp("2026-02-01"))


def span(files, days_since_ref=None):
    """(first, last) time over a list of files. days_since_ref: name of a 'days since REF' axis."""
    ds = xr.open_mfdataset(files, decode_times=days_since_ref is None, combine="nested", concat_dim="time" if days_since_ref is None else days_since_ref)
    t = ds[days_since_ref or "time"].values
    if days_since_ref:
        return REF + pd.Timedelta(days=float(t.min())), REF + pd.Timedelta(days=float(t.max()))
    return pd.Timestamp(t.min()), pd.Timestamp(t.max())


rows = [  # (label, colour, (first, last) or None, note)
    ("Atmosphere  Uwind … lwrad_down", SERIES[1], span([FRC], "time"), "3-hourly, 724 records"),
    ("Initial condition  temp salt u v", SERIES[0], span(glob.glob(IC_DIR + "ic_thetao_raw_2026*.nc")), "one record used: 2026-01-01 00:00"),
    ("Boundary u v  south north west (raw)", MARK, span(glob.glob(RAW_BRY + "[snw]*/uo_vo*.nc")), "6-hourly, 369 records"),
    ("Boundary u v  east (raw)", MARK, None, "downloading, SLURM job 63235036"),
    ("Boundary temp salt  4 sides (raw)", MARK, span(glob.glob(RAW_JAN + "*/thetao*.nc")), "6-hourly, 141 records"),
    ("Boundary zeta  4 sides (raw)", MARK, span(glob.glob(RAW_JAN + "*/zos*.nc")), "hourly, 841 records"),
    ("Boundary file  u v south north (ROMS-ready)", INK, span([BRY], "bry_time"), "to be rebuilt with 4 sides and 5 fields"),
    ("Tides  15 constituents", SERIES[2], (REF - pd.Timedelta(days=1), pd.Timestamp("2026-04-02")), "no time axis: valid for any date, phase zero 2026-01-01"),
    ("Nudging coefficients", SERIES[2], (REF - pd.Timedelta(days=1), pd.Timestamp("2026-04-02")), "no time axis: valid for any date"),
    ("Climatology  temp salt u v", MUTED, None, "not downloaded (needed only if nudging is on)"),
]

fig, ax = plt.subplots(figsize=(12, 5.2), constrained_layout=True)
ax.axvspan(*RUN, color="#e9e9e2", zorder=0, label="one-month run")
for i, (label, colour, period, note) in enumerate(rows):
    y = len(rows) - i
    if period is None:
        ax.barh(y, (RUN[1] - RUN[0]).days, left=RUN[0], height=0.55, color="white", edgecolor=colour, hatch="///", linewidth=1.2)
    else:
        ax.barh(y, (period[1] - period[0]).days + 1e-3, left=period[0], height=0.55, color=colour)
    ax.text(pd.Timestamp("2026-04-05"), y, note, va="center", fontsize=8.5, color=MUTED)
ax.set_yticks(range(1, len(rows) + 1), [r[0] for r in rows][::-1], fontsize=9.5)
for v in RUN:
    ax.axvline(v, color=INK, linewidth=0.8, linestyle=":")
ax.set_xlim(pd.Timestamp("2025-12-27"), pd.Timestamp("2026-05-20"))
ax.set_title("Time covered by each input, against the run window (grey)")
ax.tick_params(axis="x", labelsize=9)
save(fig, "data_timeline.png")
