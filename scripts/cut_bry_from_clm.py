"""
Cut one boundary strip out of the climatology raw files, for a side whose own strip was not downloaded.

    python scripts/cut_bry_from_clm.py            # uo_vo, east side, January 2026 window

The climatology raw files (climatology/raw/uo_vo_raw_<day>_<day+1>.nc, one per day, 6-hourly, 5 records
each with the next day's 00 repeated) come from the same CMEMS product as the boundary strips, so a
box cut around the boundary line is the same thing download_bry.py would have fetched. The box is the
one download_bry.py uses (boundary +-PAD deg), clipped to what the climatology covers: the climatology
ends at 185.42E and the east line is at 184.95E, so there is ~0.45 deg of data past the line.
Output: raw_jan2026/<side>/<NAME>_<side>_raw_<START>_<END>.nc, read by make_bry.py like the other sides.
"""
import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from download_bry import boundary_bboxes

GRID = "/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc"
CLM = Path("/projects/f_omg_1/moa/moana/oceanum_input/climatology/raw")
OUT = Path("/projects/f_omg_1/moa/moana/oceanum_input/boundary_cond/raw_jan2026")
NAME = "uo_vo"
SIDE = "east"
START, END = "2025-12-31", "2026-02-01"           # same window and file name as the downloaded strips
PAD = 1.0                                          # as in download_bry.py

files = sorted(CLM.glob(f"{NAME}_raw_*.nc"))
assert files, f"no {NAME} file in {CLM}"
out = OUT / SIDE / f"{NAME}_{SIDE}_raw_{START}_{END}.nc"
assert not out.exists(), f"{out} exists, delete it first"

xmin, ymin, xmax, ymax = boundary_bboxes(GRID, pad=PAD, convention="0_360")[SIDE]
print(f"{SIDE} box: lon {xmin:.2f} to {xmax:.2f}, lat {ymin:.2f} to {ymax:.2f}")

ds = xr.open_mfdataset(files, combine="nested", concat_dim="time")    # daily files overlap at 00:00
ds = ds.sortby("time").drop_duplicates("time")
ds = ds.sel(time=slice(START, pd.Timestamp(END) + pd.Timedelta("2D")))
ds = ds.sel(longitude=slice(xmin, xmax), latitude=slice(ymin, ymax))
print(f"cut: {dict(ds.sizes)}, lon {float(ds.longitude[0]):.2f} to {float(ds.longitude[-1]):.2f}, "
      f"lat {float(ds.latitude[0]):.2f} to {float(ds.latitude[-1]):.2f}")
first, last = pd.Timestamp(ds.time.values[0]), pd.Timestamp(ds.time.values[-1])
assert first <= pd.Timestamp(START) and last >= pd.Timestamp(END) + pd.Timedelta("1D"), \
    f"climatology covers {first} to {last}, not {START} to {END} + 1 day"

ds.load().to_netcdf(out)
print(f"{SIDE}: {ds.time.size} records, {first} to {last}, wrote {out}")
