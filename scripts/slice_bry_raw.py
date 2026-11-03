"""
Cut one time window out of the raw boundary strips in raw/<side>/ and write it to another folder.

    python scripts/slice_bry_raw.py                          # January 2026 window, all four sides
    python scripts/slice_bry_raw.py 2026-02-01 2026-02-28    # another window

Used to make raw_jan2026/<side>/uo_vo_<side>_raw_<START>_<END>.nc from the 3-month uo/vo
files, so make_bry.py can read uo, vo, thetao, so and zos for January from one folder.
The window is START - 1 day to END + 2 days, the same margin as download_bry.py.
A side whose raw files do not cover the window is skipped with a message.
"""
import sys
from pathlib import Path

import pandas as pd
import xarray as xr

RAW = Path("/projects/f_omg_1/moa/moana/oceanum_input/boundary_cond/raw")
OUT = Path("/projects/f_omg_1/moa/moana/oceanum_input/boundary_cond/raw_jan2026")
NAME = "uo_vo"
SIDES = ["south", "north", "west", "east"]

start = sys.argv[1] if len(sys.argv) > 1 else "2025-12-31"
end = sys.argv[2] if len(sys.argv) > 2 else "2026-02-01"
t0 = pd.Timestamp(start) - pd.Timedelta("1D")
t1 = pd.Timestamp(end) + pd.Timedelta("2D")

for side in SIDES:
    files = sorted((RAW / side).glob(f"{NAME}_{side}_raw_*.nc"))
    if not files:
        print(f"{side}: no {NAME} file in {RAW / side}, skipped")
        continue
    out = OUT / side / f"{NAME}_{side}_raw_{start}_{end}.nc"
    if out.exists():
        print(f"{side}: {out} exists, skipped")
        continue
    ds = xr.open_mfdataset(files, combine="nested", concat_dim="time")   # monthly files may overlap
    ds = ds.sortby("time").drop_duplicates("time").sel(time=slice(t0, t1))
    first, last = pd.Timestamp(ds.time.values[0]), pd.Timestamp(ds.time.values[-1])
    if first > pd.Timestamp(start) or last < pd.Timestamp(end) + pd.Timedelta("1D"):
        print(f"{side}: files cover {first} to {last}, not the run {start} to {end}; skipped")
        continue
    out.parent.mkdir(parents=True, exist_ok=True)
    ds.load().to_netcdf(out)
    print(f"{side}: {ds.time.size} records, {first} to {last}, wrote {out}")
