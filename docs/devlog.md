# Development log

Newest entry first.

## 2026-10-29

### January uo/vo strips cut from the 3-month files

- Problem: `raw_jan2026/<side>/` had thetao, so and zos for January but no
  uo/vo, while `raw/<side>/` had uo/vo for the full 3 months (south, north,
  west). A new download of the same data would take 30 to 60 min per side.
- Handling: new `scripts/slice_bry_raw.py` cuts START − 1 day to END + 2 days
  (the `download_bry.py` margin) out of the `raw/<side>/` uo/vo files and
  writes `raw_jan2026/<side>/uo_vo_<side>_raw_2025-12-31_2026-02-01.nc`.
  Monthly files that overlap are joined and sorted; a side whose files do
  not cover the window is skipped; an output that exists is not rewritten.
- Result: south, north, west written (137 records, 2025-12-31 to
  2026-02-03, 300 to 330 MB each). Values equal the source; lon, lat and
  times match the thetao strips. East is skipped until job 63241549
  (east uo/vo for January) ends; then run the script again.

### Input data briefing for a one-month run

- Problem: no single place said which ROMS input files are ready for a run
  from 2026-01-01 to 2026-02-01 (no rivers).
- Handling: new `webpage_folder/data_briefing.html`, in the same field-manual
  style as `tide_page.html`, with seven figure scripts
  `webpage_folder/fig_data_*.py` (map of all input boxes, time coverage,
  nudging band, IC maps, raw boundary strips through January, ROMS-ready
  boundary file, atmosphere forcing). `common.py` has the new paths.
- Result, from the files on disk:
  - Ready: grid, tide file, atmosphere forcing (8 fields, 3-hourly,
    2025-12-31 15:00 to 2026-04-01, no NaN), nudging file (temp, salt,
    tracer identical; no M3_NudgeCoef).
  - Partial: IC has temp, salt, u, v in four files; no zeta, ubar, vbar.
  - Not ready: boundary file has u, v, ubar, vbar for south and north only.
    Raw January thetao, so, zos are on disk for all 4 sides (no NaN at the
    edge rows), but `make_bry.py` reads only `raw/`, so job 63235037 will
    still give u and v only. East uo/vo is still downloading (63235036).
  - Absent: climatology (`climatology/` does not exist), so nudging cannot
    be on for this run unless it is downloaded.
  - No script in `scripts/` makes `moana_frc_ifs_2026-01-01_90D.nc`, and the
    file has no global attributes. Provenance is (yet to decide).
  - South edge 167.5 to 170.5°E (Campbell Plateau): vbar changes between
    6-hourly records 3x faster than elsewhere; it is in the raw CMEMS field.

## 2026-10-29

### East boundary strip and a four-side boundary file

- Problem: `raw/` had the south, north and west uo/vo strips (369 records,
  2025-12-31 to 2026-04-02 each) but no east strip. The ROMS-ready file
  `nz5km_N50_bry.nc` had only the south and north sides.
- Handling: `yaml/download_bry.yaml` SIDES is now [east]. Job 63235036
  downloads it. `scripts/make_bry.py` SIDES is now all four sides.
- Job 63235036 failed after 1 h 36 min with the same DataMesh read timeout
  as the west attempt (900 s, 8 retries, no file). The one-month east strips
  of thetao and so took minutes. Thus the east uo/vo strip is now three
  one-month jobs (`yaml/download_bry_east_{jan,feb,mar}.yaml`, jobs
  63241549, 63241550, 63241551). The chunks overlap by the script's margin;
  `make_bry.py` drops duplicate times. Job 63241552 (make-bry, all four
  sides) runs after the three (afterok).
- February (63241550) and March (63241551) each took less than 30 min.
  January (63241549) failed with the same read timeout after 1 h 53 min.
  January is now two half-month jobs (`yaml/download_bry_east_jan1.yaml`,
  `jan2.yaml`; jobs 63246202, 63246203). Job 63246204 (make-bry) runs after
  the two. Result: (yet to decide).
- DataMesh reply time does not scale with the query size: a one-month east
  strip of uo/vo took 30 min or timed out, while thetao and so one-month
  strips took minutes. Cause: ❓ UNKNOWN.
- Job 63234976 failed at once: the grid file moved to
  `/projects/f_omg_1/moa/moana/grid/` on 2026-10-26. The GRID path in
  `yaml/download_bry.yaml` and `scripts/make_bry.py` is now the new one.
  `make_ic.py`, `plot_bry_vertical_check.py` and `plot_ic_vertical_check.py`
  still have the old path.
- The yaml files moved to `yaml/`, so the job is called with the yaml path:
  `sbatch scripts/download_bry.slurm yaml/download_bry.yaml`.
- All sides still have uo and vo only in `raw/`. For a one-month test, three
  jobs download thetao (63236544), so (63236545) and zos (63236546) on all
  four sides for 2025-12-31 to 2026-02-01, one job per variable so they run
  in parallel. Configs: `yaml/download_bry_<var>.yaml`. Output goes to
  `boundary_cond/raw_jan2026/<side>/`, not `raw/`, because `make_bry.py`
  reads every file in `raw/<side>/` and these files have another time range.

## 2026-10-27

### Tide webpage: maths, phases and nodal corrections

- Problem: reviewers of `webpage_folder/tide_page.html` asked for the maths
  behind each step (complex form, transport / h, phase zero, nodal f and u,
  ellipses), for Cmax and Cmin maps of the major constituents, for a Cphase
  figure, and for a diagram of how ROMS reads the file.
- Handling: the page now shows the equations (MathJax). Step 3 gives the
  Doodson argument V, the nodal formulas from pyTMD (OTIS set), a table of
  V, f and u for the 15 constituents, the drift of f and u over the run and
  over one year, and a worked M2 example at Taranaki Bight that reproduces
  the file values (Eamp 1.1355 m, Ephase 227.90°). New figure scripts:
  `fig_cmax_cmin.py`, `fig_cphase.py`, `fig_point_current.py`.
- Found in `ROMS/Utility/tides_date.F`: ROMS reads `zero_phase_date` from
  the tide file and sets tide_start = zero_phase_date − TIME_REF itself.
  TIDE_START in `moana.in` is then ignored. The page says this.
- The grid file is now `/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc`.
  `webpage_folder/common.py` uses the new path. `scripts/make_tides.py`
  still has the old path (❓ to change before the next tide file).
- Over one year f and u drift (K2: 4 % and 5°), so a new tide file is made
  for each run year with NODAL_DATE in its middle.

### Old reference date removed

- Problem: the old TIME_REF / REF_DATE of 2010 was still in `docs/devlog.md`,
  `Apps/moana/params.yaml` (moana_in candidate), `misc_scripts/plot_tide_file.py`
  and `webpage_folder/tide_page.html`.
- Handling: all of them now give 2026-01-01, the model start, or do not give
  the old date. `moana.in`, `make_bry.yaml`, `make_ic.py` and `make_tides.py`
  already used 2026-01-01. The tide file on disk has zero_phase_date 20260101.

## 2026-10-26

### Climatology file scripts

- Problem: no script made the ROMS climatology file (CLMNAME). With the
  `moana.in` switches, ROMS reads only u, v, temp and salt from it.
- Handling: new `scripts/download_clm.py` (config `download_clm.yaml`) and
  `scripts/make_clm.py`. The download is the IC request (full grid) for
  START − 1 day to END + 2 days, one query per 31 days. `make_clm.py` uses
  the `make_ic.py` method on each record and writes one file per variable.
  The time names are the ROMS defaults: `v3d_time`, `temp_time`, `salt_time`.
- Test: on the 2026-01-01 raw IC files (5 records), the first record agrees
  with the IC files to 2e-6 °C and 3e-8 m/s. Each record takes approximately
  3 s, and the peak memory is 2.1 GB.
- Test of the download: one 1-day chunk of thetao (5 records, 160.6 to
  185.4°E) took approximately 10 min. Thus the full download can take one
  day or more. Two chunks that share one record give 9 records, not 10.
- Record interval (6-hourly or daily) and use of nudging: (yet to decide).

### Webpage for make_tides.py

- Problem: no simple explanation of the steps in `scripts/make_tides.py`.
- Handling: new folder `webpage_folder/`. `tide_page.html` explains each
  step and why it is necessary. `fig_*.py` (8 scripts, shared code in
  `common.py`) write the figures to `webpage_folder/figures/`.
- Result from `fig_coast_fill.py`: 354 of 174292 ROMS water points touch
  TPXO land. From `fig_depth_currents.py` (M2, no nodal correction): TPXO
  velocity gives max Cmax 10.05 m/s and 53 points > 2 m/s. Transport /
  ROMS h gives max Cmax 1.36 m/s and 0 points > 2 m/s.

### Tide file: phase zero at the model start

- Problem: `scripts/fetch_tpxo.py` was deleted, but `make_tides.py` needs
  its output. In `make_tides.py`, REF_DATE was an old date, and GRID was
  `grd_moana5km.nc`. That file is not in `/projects/f_omg_1/moa/moana/` now.
- Handling: `fetch_tpxo.py` is back from git. A new download is identical to
  `Input/tides/tpxo9_atlas_v5_moana.nc` (same DataMesh cache hash). TPXO has
  no time axis, so the run dates do not change the download.
- REF_DATE is now 2026-01-01, the model start. The run is 3 months, so
  NODAL_DATE stays 2026-02-15. GRID is now `moana_grid_N50.nc`, which has the
  same lon, lat, h and mask (`make_N50_grid.py` changes only the vertical
  levels). `make_tides.py` wrote `Input/tides/moana_tides.nc` again.
- Test: the old file (old phase zero) and the new file give the same
  elevation on 2026-01-01, 2026-02-15 and 2026-03-31 (max |diff| < 1e-9 m).
  Amplitudes and Cmax are the same.
- The tide files and `fetch_tpxo.log` are now in
  `oceanum_input/tide_forcing/`, not in `Input/tides/`. The paths in
  `fetch_tpxo.py`, `make_tides.py`, `plot_tides.py` and `plot_tide_file.py`
  are changed. `make_tides.py` wrote the file again: the data did not
  change, and the `source` attribute now gives the new TPXO path.

## 2026-10-23

### Initial condition: vertical interpolation check

- Problem: the same question as for the boundary file. Do features with
  the shape of the bathymetry come from CMEMS, from the vertical
  interpolation, or from the plot?
- Handling: in `scripts/make_ic.py`, new functions `horizontal()` and
  `vertical()`. The variable is now the first argument (default salt). The
  raw file is chosen from the variable (u and v use `ic_uo_vo_raw`). The
  script also writes `ic_zlevels_<var>_2026-01-01.nc`: the field after the
  horizontal step only. Job 62929211 made temp, salt, u and v again. All 4
  files are identical to the old files (max |diff| = 0).
- New `scripts/plot_ic_vertical_check.py` makes sections (middle row and
  middle column) and profiles in `concept_figures/ic_vertical_check/`. In
  `misc_scripts/plot_ic.py` and `misc_scripts/plot_ic_vorticity.py`, the
  section panel uses gouraud shading now.
- Result: no NaN at ocean points. At s-levels within 1 m of a CMEMS level,
  max |ROMS − CMEMS| is 0.50 °C, 0.38 psu, 0.05 m/s (u) and 0.09 m/s (v),
  at coastal points with h = 11 to 16 m. This is the CMEMS gradient times
  the distance. The bands that follow the bathymetry come from "nearest"
  shading.
- In 10.5 % of the ocean columns, ROMS is deeper than the CMEMS seafloor
  (median 295 m deeper). The bottom s-levels there get values from the
  same-depth fill in `make_ic.py`, not from CMEMS data at that point.
  Example: 5.7 °C at 1000 m near 167.6°E 32.4°S, where CMEMS has water only
  to 40 m. These values are also in the CMEMS sections.

### Boundary sections: features with the shape of the bathymetry

- Problem: the boundary sections showed bands that follow the bathymetry.
  The source was not known: CMEMS, the vertical interpolation, or the plot.
- Handling: in `scripts/make_bry.py`, `to_line()` calls two new functions,
  `horizontal()` and `vertical()`. New settings START and CHECK_TIME. The
  script also writes `bry_zlevels_<CHECK_TIME>.nc`: the boundary lines after
  the horizontal step only, on the CMEMS levels. The interpolation did not
  change. Job 62928670 made a boundary file that is identical to the old
  file (max |diff| = 0 for all variables).
- New `scripts/plot_bry_vertical_check.py` makes sections (CMEMS levels
  and s-levels) and profiles at 4 points per side in
  `concept_figures/bry_vertical_check/`. The s-level panels use gouraud
  shading. In `misc_scripts/plot_bry.py`, the s-level panel uses gouraud
  shading now.
- Only uo and vo for south and north are on disk, so the check uses u and
  v. temp and salt are (yet to decide) (data not downloaded).
- Result (2026-01-01T00): no NaN at ocean points. At s-levels within 1 m
  of a CMEMS level, max |ROMS − CMEMS| is 0.010 to 0.040 m/s. This is the
  CMEMS gradient times the distance. The bands on the slopes come from
  "nearest" shading. With gouraud shading, they are not there. The flow
  along the slopes is also in the CMEMS sections.

### TIME_REF in moana.in

- Problem: `Apps/moana/Runs/moana.in` had an old TIME_REF.
- Handling: TIME_REF is 20260101.0d0 now. DSTART (199302) is not changed.
  It is days since TIME_REF, so it must agree with the new TIME_REF.
  `make_tides.py` (REF_DATE), `make_bry.yaml` (TIME_REF) and `make_ic.py`
  use 2026-01-01.

### make_bry.py test (make_ic.py style)

- Problem: the new `scripts/make_bry.py` did not run. The grid file
  `nz_grid_N50.nc` does not exist. Only `uo` and `vo` for south and north
  are downloaded.
- Handling: GRID is `moana_grid_N50.nc`. SIDES is south and north. The
  script skips variables that are not in the raw files and prints them.
- Test: 369 times (6-hourly, 2025-12-31 to 2026-04-02). Run time is 5.5 min,
  memory is 5 GB. u agrees with a scipy interpolation to 1e-16 at wet
  points. ubar agrees with the Hz-weighted mean of u. No NaN.
- `make_bry.yaml` is for the old version of the script. The new script does
  not read it.
- 2-day test: new setting TIMES (2026-01-01 00:00 to 2026-01-03 00:00, 9
  records). Output is in `boundary_cond/roms-ready/` (new directory).
  `misc_scripts/plot_bry.py` makes `concept_figures/bry_<side>.png`: a u and
  v section at the first record, and ubar and vbar for all records.
- Full run: `scripts/make_bry.slurm` (job 62908208, halk0105, 1 CPU). TIMES
  is all 369 records. make_bry.py now prints the read time and the fill +
  interpolation time for each side. South: read 38.4 s, fill +
  interpolation 88.0 s. North: read 34.9 s, fill + interpolation 80.6 s.
  Total wall time 5 min 35 s, peak memory 2.6 GB. The 2-day file is
  replaced.

### make_tides.py (tide file in Python)

- Problem: the tide file code (Code-Commons `examples/tides`) is MATLAB. It
  needs the OTPS program `extract_HC`, t_tide and other MATLAB toolboxes.
- Handling: new `scripts/make_tides.py` (about 90 lines). It reads the
  DataMesh TPXO9-atlas-v5 cut `Input/tides/tpxo9_atlas_v5_moana.nc` with
  xarray. TPXO land cells get the nearest TPXO water cell, then bilinear
  interpolation to the rho points. pyTMD gives the nodal corrections and the
  current ellipses. Phase is zero at REF_DATE (V from REF_DATE, f and u from
  NODAL_DATE), as in `otps2frc_v7.m`. Output variables and units are the
  same as the MATLAB file.
- Differences from the MATLAB: all ROMS water points get a value (MATLAB
  fills only the edge rows and uses the mean of the phases, which is wrong
  near 0/360°). Currents are TPXO transport / ROMS h (MATLAB: TPXO
  velocity). All 15 TPXO constituents (MATLAB: 12).
- Test 1: a test grid in the Ross Sea with CATS2008 (pyTMD test data). The
  ROMS sum (set_tides.F) of the file agrees with a direct pyTMD sum to 1e-13
  for zeta, u and v when the nodal values are fixed. With nodal values that
  change in time, the difference after 30 days is 1 to 3 mm.
- Test 2: Moana grid `grd_moana5km.nc` (the same lon, lat, mask and h as
  `moana_grid_N50.nc`). The Oceanum Re/Im sign is the same as in the OSU
  TPXO files (M2 agrees to 1e-8 m). The file agrees with the raw TPXO at
  deep points to 5e-16 m.
- Problem: TPXO velocity is TPXO transport / TPXO depth. On the shelf south
  of Stewart Island the TPXO depth is 7 to 16 m, but ROMS h is 130 to
  160 m. There, the raw TPXO M2 speed is up to 12.5 m/s, and 50 ROMS cells
  had Cmax > 2 m/s.
- Handling: currents are TPXO transport / ROMS h. Then the tidal transport
  into ROMS is the same as in TPXO. Max Cmax is now 1.32 m/s (Cook Strait,
  h = 29 m). No cell has Cmax > 2 m/s. On the open edges, TPXO depth / ROMS
  h is 0.69 to 2.04, and Cmax is 0.26 m/s or less.
- Output: `Input/tides/moana_tides.nc`. 15 constituents, REF_DATE =
  TIME_REF + TIDE_START in `Apps/moana/Runs/moana.in` (now 2026-01-01,
  TIDE_START = 0), NODAL_DATE 2026-02-15 (middle of the
  boundary data on disk). Run time 15 s, memory 1 GB, no NaN. Eamp is up to
  1.24 m (M2, Taranaki Bight). A ROMS sum many years after REF_DATE agrees
  with a direct sum to 1e-10 m.
- `misc_scripts/plot_tide_file.py` makes `concept_figures/tide_file.png`:
  M2 and K1 amplitude and phase, and M2 Cmax.
- If TIME_REF or TIDE_START changes, set REF_DATE again. If the run period
  changes (M9-T1), set NODAL_DATE to its middle. In 2026, f is 1.18 for O1
  and 1.30 for K2.
- Choice "currents = TPXO transport / ROMS h" is Proposed. It is not in
  `docs/decisions.md`, because that file is deleted (commit 83d0b32).

### download_bry.py review

- Problem: the docstring of `scripts/download_bry.py` said "daily means",
  but the source is 6-hourly. It said that all output longitudes are 160 to
  186, but the east file has −176 to −174. The checks used `assert`, which
  `python -O` removes. The checks did not find missing records or a strip
  that has only NaN. The config path was a fixed path in `/scratch`.
- Handling: the docstring is correct now. `check_coverage` raises
  `ValueError`. It also checks that the time step is regular and that each
  variable has data. The config is the first argument, default
  `download_bry.yaml` at the repo root. The `--list` feature is removed.
- Test: the boxes did not change. The south and north files (2026-01-01 to
  2026-03-31) pass the new checks.
- New `misc_scripts/plot_bry_strips.py` makes
  `concept_figures/bry_strip_<side>.png`. Each figure shows the requested box,
  the split at 180°, the downloaded surface speed, and a zoom on the rho-, u-
  and v-points of the edge.
- One run gets one DATASOURCE. The boundary file also needs thetao, so and
  zos. Each needs its own run.
- New `scripts/download_bry.slurm` runs `download_bry.py` as a SLURM job
  (p_omg_1, 16 GB, 6 h). In `download_bry.yaml`, SIDES is now [west, east], because
  south and north are already on disk. Job 62908396 downloads west and east
  for 2026-01-01 to 2026-03-31.
- Job 62908396 failed on the west side after 2 h. DataMesh did not send a
  reply in 900 s, 8 times (`DatameshConnectError`, read timeout). No file
  was written. SLURM showed COMPLETED, because the last line of the job
  script was `echo`. The script now exits with the python exit status.
  Fix for the timeout is (yet to decide).

### Figures of the ROMS-ready initial condition

- Problem: there were no figures to check the ROMS-ready IC files
  (`initial_cond/roms_ready/ic_<var>_2026-01-01.nc`).
- Handling: new `misc_scripts/plot_ic.py` makes
  `concept_figures/ic_<var>_2026-01-01.png` for temp, salt, u and v. Each
  figure shows the top s-level, the bottom s-level and a west-east section
  at 42.4°S. The IC files have no coordinates, so lon, lat, h and mask come
  from `moana_grid_N50.nc`.
- Result: no NaN at ocean points. temp 0.52 to 24.24 °C, salt 32.55 to
  35.80 PSU, u −0.53 to 0.94 m/s, v −0.82 to 0.78 m/s.
- There is no zeta IC file in `roms_ready/`.
- New `misc_scripts/plot_ic_vorticity.py` makes
  `concept_figures/ic_vorticity_2026-01-01.png`: ζ/f from
  `xroms.relative_vorticity` (xroms 0.6.2) on psi-points and w-levels. The
  top and bottom w-levels are 0 (xroms has no derivative there), thus the
  maps use the first w-level inside the water. ζ/f is −1.92 to 1.17.

## 2026-10-21

### pyroms install

- Problem: `pip install -e pyroms/...` failed. The pyroms `setup.py` files
  use `numpy.distutils`. `moana_python` has Python 3.12 and numpy 2, which do
  not have `numpy.distutils`. `copernicusmarine` (>= 2.4) needs numpy >= 2.1,
  thus pyroms cannot go in `moana_python`.
- Handling: new conda env `moana_pyroms` (Python 3.11, numpy 1.26,
  setuptools < 60), in `env/moana_pyroms.yml` and `env/moana_pyroms.lock.txt`.
  New `scripts/install_pyroms.sh` clones ESMG/pyroms at commit 1370d22 (if
  `pyroms/` is not there) and installs pyroms, pyroms_toolbox,
  bathy_smoother and SCRIP. `pyroms/` is in `.gitignore`.
- SCRIP: f2py read `pyscrip.f90` as free-form, but it is fixed-form. The
  import then failed with "undefined symbol: unknown_subroutine_". The
  script builds SCRIP in a temporary copy with a `! -*- fix -*-` first line.
  The pyroms clone does not change.
- `env/moana_python.yml` does not list `oceanum`, `cfgrib`,
  `python-eccodes`, `pytmd` and `copernicusmarine`, but the env has them.
  Fix is (yet to decide).

## 2026-10-20

### ECMWF IFS forcing on DataMesh: which period is available

- Problem: the entry below says that DataMesh has no ECMWF archive for 2025.
  This is not correct. DataMesh shows "2024 to live" for
  `ecmwf_ifs_0p25_oper_sfc`, but the time dimension has only 85 steps.
- Cause: each query gets one forecast cycle. With no `cycle` parameter, you
  get the latest cycle. The "2024 to live" range is the range of cycles, not
  one time series. One 00 or 12 UTC cycle has 85 steps: 49 steps at 3 h
  (+0 to +144 h) and 36 steps at 6 h (+150 to +360 h).
- Handling: to get an earlier cycle, add
  `parameters={"cycle": "YYYYMMDDHH"}` to `dm.query`.
- Available cycles:

  | Datasource | Cycles | Model |
  |---|---|---|
  | `ecmwf_ifs_0p25_oper_sfc_2024` | 00 and 12 UTC, 2024-03-18 12 UTC to 2024-11-12 00 UTC | IFS 48r1, to +240 h |
  | `ecmwf_ifs_0p25_oper_sfc` | 2024-11-12 12 UTC to now. 06 and 18 UTC cycles (to +144 h) start 2026-05-12. | IFS 49r1 and later, to +360 h |
  | `ecmwf_wind10m_0p25_nowcast` | One continuous series, 3-hourly, 2025-10-21 12 UTC to now | u10 and v10 only |

  The single-field sets (`ecmwf_msl_0p25`, `ecmwf_t2m_0p25`, `ecmwf_tp_0p25`,
  `ecmwf_wind10m_0p25`, `ecmwf_tprate_0p25`) have only the latest forecast.
- Test: 7 cycles from 2024-03-18 to 2026-06-01, on one point near
  Wellington. Each cycle had all 8 ROMS forcing fields: u10, v10, msl, t2m,
  d2m, tp, ssrd, strd. The fluxes (tp, ssrd, strd) are NaN at step 0. A
  cycle before the first cycle of a datasource gives an error. The nowcast
  has no gap. The other cycles are not examined, so gaps are possible.
- Grid: 0.25°. Longitude is 0 to 360, thus there is no cut at 180E.
- Result for the run period (M9-T1): with ECMWF forcing, the run cannot
  start before 2024-03-18. A run across 2024-11-12 uses two IFS versions.
- Next steps: (yet to decide)
  - Make one time series: join the +0 to +12 h steps of each 00 and 12 UTC
    cycle. This is approximately 730 queries for each year (25 to 70 s for
    each query).
  - The datasource text says: for many cycles, ask the Oceanum data team
    for a bulk extraction.
  - Do a scan of all cycles for gaps.

- Problem: no script made the ROMS boundary file from the raw DataMesh files.
- Handling: new `scripts/make_bry.py` with config `make_bry.yaml`. It reads
  only a strip around each open edge, fills land cells with the nearest wet
  cell, and interpolates bilinearly in longitude and latitude and linearly
  in depth (zeta = 0). It rotates uo and vo to the grid. ubar and vbar are
  the depth means of u and v on the ROMS levels. Longitude is 0 to 360, so
  tiles on the two sides of 180E join. The script stops if the source does
  not cover an edge point.
- Test: 2025-01-01 data, the west files plus a new east tile (−180 to
  −174.5). The values agree with `xarray.interp` to 1e-6 °C. Cs_r agrees
  with the grid file. Run time is 19 s.
- DataMesh has no daily-mean CMEMS physics data. Thus T, S, u and v are
  6-hourly and zos is hourly; each field has its own time variable. The
  hourly zos has no tides (24 h range 1 to 2 cm), so it agrees with
  ADD_FSOBC.

- Problem: `scripts/download_input.py` asks for longitude 160.5 to 185.5.
  CMEMS longitude is −180 to 180, so the files stop at 179.92. 22.5 % of the
  Moana ocean points and the full east boundary have no data.
- Handling: `misc_scripts/plot_lon_convention.py` makes
  `concept_figures/lon_convention.png`, which shows the problem. The fix to the
  script is (yet to decide).
- `ecmwf_ifs_0p25_oper_sfc` uses longitude 0 to 360, so it has no cut at 180.
  But a month-by-month scan of the ECMWF sets on DataMesh found only one
  forecast in each set: the latest one (from 2026-10-20), or 2024-11-12 to
  2024-11-22 in `ecmwf_ifs_0p25_oper_sfc_2024`. There is no ECMWF archive for
  2025 or 2026-01-01. `era5_mslp` has data for 2026-01-01.


## 2026-12-04
### 4D-Var initial conditions STD from the Moana Ocean Hindcast (issue #30)

- Problem: RBL4D-Var needs the initial conditions STD file (`STDnameI`).
  `moana4dvar.h` has no `STD_MODEL`, no `BALANCE_OPERATOR` and no
  `ADJUST_*` option, thus this is the only STD file.
- Handling: new `scripts/make_std.py` and `scripts/make_std.slurm`. The
  script reads the Moana Backbone v2.2 daily averages through OPeNDAP and
  writes one file for each calendar month, `moana_std_i_<mon>.nc`. The
  method is the same as `roms_matlab/4dvar/d_std.m`. ROMS reads only
  record 1 of an STD file (`STDrec = 1` in `rbl4dvar.F`), thus the cycle
  script must select the file for the month of the cycle.
- The hindcast grid is the Moana 2.0 grid (397 × 467, N = 50, Vtransform 2,
  Vstretching 5, θs 6, θb 2, Tcline = hc = 250 m). The script compares h,
  the masks, Cs_r and hc with `moana_grid_N50.nc` and stops if they differ.
- Samples: years 1994 to 2020 (1993 is spin-up), every 7th day. The server
  gives approximately 0.6 MB/s for each connection, and one day of the 7
  fields is approximately 150 MB.
- Test: fake data only. The STD agrees with `numpy.std(ddof=1)` to 1e-9.
- Next step: run January on Amarel and examine the time for each sample.


