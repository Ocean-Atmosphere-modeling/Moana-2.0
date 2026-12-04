#!/usr/bin/env python3
"""
Author: Suman Shekhar

Download satellite sea surface temperature over the ROMS grid from Oceanum DataMesh, to validate
the forecast run (1 to 14 November 2026).

  export DATAMESH_TOKEN=...
  python scripts/download_sst_obs.py

Source: OSTIA (UK Met Office), the CMEMS product SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001.
One gap-free map per day on a 0.05 degree grid. analysed_sst is the foundation SST in kelvin:
the temperature just below the surface without the daytime warming of the top metre.

Output: OUT, one file with the native variable names and grid, cut to the grid box plus 0.5 deg.
"""
from pathlib import Path

import pandas as pd
from oceanum.datamesh import Connector

from download_bry import check_coverage, query_bbox
from download_input import bbox_from_grid

GRID = "/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc"
START = pd.Timestamp("2026-11-01")          # first day of the forecast run
END = pd.Timestamp("2026-11-14")            # last full day of the forecast run
SOURCE = {
    "DATASOURCE": "metoffice-glo-sst-l4-nrt-obs-sst-v2",
    "VARIABLES": ["analysed_sst", "analysis_error", "mask"],     # mask: 1 = open sea
    "LON_CONVENTION": "-180_180",
}
OUT = Path(f"/projects/f_omg_1/moa/moana/validation/sst/ostia_{START:%Y-%m-%d}_{END:%Y-%m-%d}.nc")


def main():
    dm = Connector()  # token from DATAMESH_TOKEN
    bbox = bbox_from_grid(GRID, convention=SOURCE["LON_CONVENTION"])
    print(f"datasource={SOURCE['DATASOURCE']}, bbox={bbox}, time=[{START}, {END}]")

    ds = query_bbox(dm, SOURCE, bbox, START, END)
    check_coverage(ds, bbox, START, END)
    days = pd.date_range(START, END, freq="D")
    if len(ds.time) != len(days):
        raise ValueError(f"{len(ds.time)} daily maps, expected {len(days)}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    ds.to_netcdf(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
