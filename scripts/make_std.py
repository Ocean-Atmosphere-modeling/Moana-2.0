
"""
4D-Var initial-condition STD for one month, from the Moana hindcast daily averages.
Same method as roms_matlab/4dvar/d_std.m, but with every STRIDE-th day only (the server is slow).

    python scripts/make_std.py 1      # January -> OUT_DIR/moana_std_i_jan.nc

ROMS reads only record 1 of an STD file, so there is one file per month.
"""
import sys
import numpy as np
import xarray as xr

GRID = "/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc"
SRC = "http://131.203.52.77:6443/thredds/dodsC/moana/NZB/moana_backbone_v2.2/avg/nz5km_avg_{}{:02d}.nc"
OUT_DIR = "/projects/f_omg_1/moa/moana/4DVar_input/std"
YEARS = range(1994, 2021)   # 1993 is spin-up
STRIDE = 7                  # every 7th day
VARS = ["zeta", "ubar", "vbar", "u", "v", "temp", "salt"]

month = int(sys.argv[1])
mon = "jan feb mar apr may jun jul aug sep oct nov dec".split()[month - 1]

# 1. The hindcast grid must be the Moana 2.0 grid
grid = xr.open_dataset(GRID)
src = xr.open_dataset(SRC.format(YEARS[0], month), engine="netcdf4")
assert (src.mask_rho.values == grid.mask_rho.values).all(), "masks differ"
assert np.abs(src.h.values - grid.h.values).max() < 0.01, "h differs"
assert np.abs(src.Cs_r.values - grid.Cs_r.values).max() < 1e-6, "s-levels differ"

# 2. Sums of d and d^2, with d = x - first sample (the shift keeps precision)
n, x0, s1, s2 = 0, None, 0, 0
for year in YEARS:
    ds = xr.open_dataset(SRC.format(year, month), engine="netcdf4")[VARS]
    for k in range(0, ds.sizes["ocean_time"], STRIDE):
        x = ds.isel(ocean_time=k).reset_coords(drop=True).load().astype("f8")
        x0 = x if x0 is None else x0
        d = x - x0
        s1, s2, n = s1 + d, s2 + d**2, n + 1
        print(year, "day", k + 1, flush=True)

# 3. Unbiased STD; land = 0
std = np.sqrt(((s2 - s1**2 / n) / (n - 1)).clip(min=0)).fillna(0)

# 4. Write one record at ocean_time = 0
std = std.expand_dims(ocean_time=[0.0])
std.ocean_time.attrs["units"] = "seconds since 2026-01-01 00:00:00"
std.attrs = {"source": SRC, "years": f"{YEARS[0]}-{YEARS[-1]}", "stride_days": STRIDE, "samples": n}
out = f"{OUT_DIR}/moana_std_i_{mon}.nc"
std.to_netcdf(out, encoding={v: {"_FillValue": None} for v in std.variables})
print("wrote", out, "samples:", n)
