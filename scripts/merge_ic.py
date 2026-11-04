"""
Join the per-variable initial files of make_ic.py into the one file ROMS reads as ININAME.

    python scripts/merge_ic.py            # -> initial_cond/roms_ready/ic_2026-01-01.nc

ROMS needs zeta, ubar, vbar, u, v, temp and salt in a single initial file. make_ic.py writes
zeta, u, v, temp and salt one file each; ubar and vbar are made here as the thickness-weighted
depth means of u and v (layer thickness dz from xroms with zeta = 0, as in make_bry.py).
"""
import xarray as xr
import xroms

GRID = "/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc"
DIR = "/projects/f_omg_1/moa/moana/oceanum_input/initial_cond/roms_ready"
DATE = "2026-01-01"
REF_TIME = "2026-01-01"                            # TIME_REF in ocean.in
OUT = f"{DIR}/ic_{DATE}.nc"

# 1. The five per-variable files
ic = xr.merge([xr.open_dataset(f"{DIR}/ic_{v}_{DATE}.nc") for v in ["zeta", "temp", "salt", "u", "v"]])
assert ic.sizes["ocean_time"] == 1
print(f"read zeta, temp, salt, u, v: {dict(ic.sizes)}")

# 2. ubar, vbar: depth mean of u and v, weighted by the layer thickness (zeta = 0)
g = xr.open_dataset(GRID)
g["zeta"] = xr.zeros_like(g.h)
grid, _ = xroms.roms_dataset(g, Vtransform=2)
for v, dz, mask in (("u", grid.dz_u.rename(eta_rho="eta_u"), g.mask_u),
                    ("v", grid.dz_v.rename(xi_rho="xi_v"), g.mask_v)):
    dz = dz.reset_coords(drop=True).drop_vars(dz.coords, errors="ignore")
    bar = (ic[v] * dz).sum("s_rho") / dz.sum("s_rho")
    ic[f"{v}bar"] = bar.where(mask.values == 1, 0.0).reset_coords(drop=True)
    ic[f"{v}bar"].attrs = {"long_name": f"vertically integrated {v}-momentum component", "units": "meter second-1"}
    print(f"{v}bar: {float(ic[f'{v}bar'].min()):.3f} to {float(ic[f'{v}bar'].max()):.3f} m/s")

# 3. Write
ic = ic.drop_vars([c for c in ic.coords if c != "ocean_time"])          # no index coords on s_rho/eta/xi
for v in ic.data_vars:
    assert not ic[v].isnull().any(), f"NaNs in {v}"
    ic[v].attrs["time"] = "ocean_time"
ic["ocean_time"].encoding = {"units": f"seconds since {REF_TIME}", "calendar": "proleptic_gregorian", "dtype": "float64"}
ic.attrs = {"title": "ROMS initial conditions from CMEMS via DataMesh", "grid": GRID, "Vtransform": 2,
            "N": ic.sizes["s_rho"], "source": "scripts/make_ic.py + scripts/merge_ic.py"}
ic.to_netcdf(OUT)
print(f"Wrote {OUT}: {sorted(ic.data_vars)} {dict(ic.sizes)}")
