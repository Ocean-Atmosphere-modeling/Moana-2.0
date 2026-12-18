# Model Configuration

Moana 2.0 is a regional ROMS configuration for New Zealand waters, based on the
Moana Ocean Hindcast. The physics are set by two files:

- Path: [`projects/f_omg_1/moa/Nikki_run/moana.h`]: compile-time (CPP) options
- Path: [`projects/f_omg_1/moa/Nikki_run/moana.in`]: run-time parameters and input files

**ROMS version:** `roms-4.2-39-g57aecf58` (pinned submodule, 2026-09-18).
In ROMS 4.x, tracer advection, rivers, climatology/nudging and lateral boundary
conditions are set in `moana.in`, **not** with CPP flags in the header.

---

## 1. Compile-time options (`moana.h`)

| Category | Options | What it does |
|---|---|---|
| Grid | `SPHERICAL`, `CURVGRID`, `MASKING` | Curvilinear lon/lat grid with land mask |
| Momentum | `SOLVE3D`, `UV_ADV`, `UV_COR`, `UV_QDRAG` | 3D primitive equations, momentum advection, Coriolis, quadratic bottom drag |
| Pressure gradient | `DJ_GRADPS` | Splines density Jacobian, reduces pressure-gradient error over steep bathymetry |
| Tracers / EOS | `SALINITY`, `NONLIN_EOS` | Temperature and salinity, nonlinear equation of state |
| Horizontal mixing | `UV_VIS2` + `MIX_S_UV`; `TS_DIF2` + `MIX_ISO_TS` | Harmonic viscosity along sigma levels; harmonic diffusion along isopycnals |
| Vertical mixing | `MY25_MIXING`, `KANTHA_CLAYSON`, `N2S2_HORAVG`, `SPLINES_VDIFF`, `SPLINES_VVISC` | Mellor–Yamada 2.5 closure with Kantha–Clayson stability functions |
| Surface forcing | `BULK_FLUXES`, `SOLAR_SOURCE`, `LONGWAVE_OUT`, `EMINUSP` | Bulk fluxes from atmospheric fields; outgoing longwave computed by ROMS; penetrating shortwave; E–P freshwater flux |
| Sea-level pressure | `ATM_PRESS`, `PRESS_COMPENSATE` | Inverse-barometer effect; also added to boundary sea level, which lacks it |
| Tides | `SSH_TIDES`, `UV_TIDES`, `ADD_FSOBC`, `ADD_M2OBC` | Tidal elevation and barotropic currents added to the boundary data |
| Open boundaries | `RADIATION_2D` | Tangential phase speed in radiation conditions (types set in `moana.in`) |
| Bottom fluxes | `ANA_BTFLUX`, `ANA_BSFLUX` | Zero heat and salt flux through the seafloor |
| Output | `AVERAGES` | Time-averaged output file |

---

## 2. Run-time parameters (`moana.in`)

### Grid and vertical coordinate

| Parameter | Value | Notes |
|---|---|---|
| `Lm` × `Mm` | 395 × 465 interior points | 397 × 467 ρ-points (~5 km), same grid as the paper |
| `N` | 50 | Vertical levels |
| `Vtransform` | 2 | Shchepetkin (2005) transformation |
| `Vstretching` | 5 | Souza et al. (2015) stretching: thin, uniform surface layer for SST assimilation |
| `THETA_S`, `THETA_B` | 6.0, 2.0 | Surface and bottom stretching (as in the paper) |
| `TCLINE` | 250 m | Critical depth h<sub>c</sub> |

### Time stepping

| Parameter | Value | Notes |
|---|---|---|
| `DT` | 100 s | Baroclinic time step |
| `NDTFAST` | 44 | Barotropic step ≈ 2.3 s |
| `TIME_REF` | 2026-01-01 | Time origin for output and `DSTART` |
| `TIDE_START` | 0 | Tidal phases referenced to `TIME_REF` (2026-01-01 00:00) |

`NTIMES` and `DSTART` change from run to run (e.g. `DSTART = 304` and
`NTIMES = 12096` give 14 days starting 2026-11-01).

### Tracer advection

| Tracer | Horizontal | Vertical |
|---|---|---|
| Temperature, salinity | `SU3` (split 3rd-order upstream) | `C4` (4th-order centered) |

### Lateral boundary conditions

```text
                    West    South   East    North
LBC(isFsur) ==      Cha     Cha     Cha     Cha      ! free surface: Chapman implicit
LBC(isUbar) ==      Fla     Fla     Fla     Fla      ! 2D momentum: Flather
LBC(isVbar) ==      Fla     Fla     Fla     Fla
LBC(isUvel) ==      RadNud  RadNud  RadNud  RadNud   ! 3D momentum: radiation + nudging
LBC(isVvel) ==      RadNud  RadNud  RadNud  RadNud
LBC(isMtke) ==      Gra     Gra     Gra     Gra      ! turbulence: gradient
LBC(isTvar) ==      RadNud  RadNud  RadNud  RadNud   ! temperature
                    RadNud  RadNud  RadNud  RadNud   ! salinity
VolCons     ==      F       F       F       F        ! off (tides are on)
```

Boundary nudging time scales: `TNUDG = M3NUDG = 1 day` on outflow, with
`OBCFAC = 10` (inflow nudging 10× stronger, ≈ 0.1 day).

### Climatology nudging (sponge)

| Switch | Value |
|---|---|
| `LtracerCLM`, `LnudgeTCLM` | T T (temperature and salinity) |
| `Lm2CLM`, `Lm3CLM`, `LnudgeM2CLM`, `LnudgeM3CLM` | F |
| Nudging coefficients | `nz5km_nudgcoef_200km_1day.nc`: 1 day⁻¹ at the boundary, decreasing to 0 at 200 km |

### Mixing and drag

| Parameter | Value |
|---|---|
| `TNU2` (tracers) | 25 m² s⁻¹ |
| `VISC2` (momentum) | 5 m² s⁻¹ |
| `AKT_BAK`, `AKV_BAK` | 1 × 10⁻⁵ m² s⁻¹ |
| `AKK_BAK`, `AKP_BAK` | 5 × 10⁻⁶ m² s⁻¹ |
| `RDRG2` | 1 × 10⁻³ (quadratic bottom drag) |
| `GAMMA2` | 1 (free slip) |
| `RHO0` | 1025 kg m⁻³ |

### Surface forcing

| Parameter | Value |
|---|---|
| `BLK_ZW` | 10 m (winds) |
| `BLK_ZT`, `BLK_ZQ` | 2 m (air temperature, humidity) |
| `WTYPE` | 1 (Jerlov type I, clear open ocean) |

### Rivers

Off (`LuvSrc = F`, `LwSrc = F`, `LtracerSrc = F F`).

### Output

| File | Interval | Contents |
|---|---|---|
| History (`NHIS = 36`) | hourly | 3D/2D velocity (east/north), w, ζ, T, S, depths, surface stress and fluxes, mixing coefficients |
| Quicksave (`NQCK = 36`) | hourly | ζ, surface T/S, atmospheric fields and surface fluxes |
| Averages (`NAVG = 864`) | daily | u, v, w, ω, ū, v̄, ζ, T, S |
| Restart (`NRST = 864`) | daily | Last two records kept (`LcycleRST = T`) |

### Parallel decomposition

`NtileI × NtileJ = 8 × 8` → 64 MPI processes.

---

## 3. Input files

| Keyword | File | Source | Made by |
|---|---|---|---|
| `GRDNAME` | `moana_grid_N50.nc` | Moana grid and bathymetry | *TODO* |
| `ININAME` | `ic_YYYY-MM-DD.nc` | Oceanum | *TODO* |
| `BRYNAME` (4 files) | `bry_zeta.nc`, `bry_uv.nc`, `bry_temp.nc`, `bry_salt.nc` | Oceanum / CMEMS *(product ID TODO)* | *TODO* |
| `CLMNAME` (2 files) | `clm_temp_*.nc`, `clm_salt_*.nc` | CMEMS *(product ID TODO)* | *TODO* |
| `NUDNAME` | `nz5km_nudgcoef_200km_1day.nc` | Generated | *TODO* |
| `TIDENAME` | `moana_tides.nc` | TPXO *(version and constituents TODO)* | *TODO* |
| `FRCNAME` | `moana_frc_ifs_*_fc.nc` | ECMWF IFS 0.25° oper sfc, 00Z/12Z cycles, +3 to +12 h | `Scripts/download_atm.py` + `yaml/download_atm.yaml` |

---


## 4. Notes for running

- `RAMP_TIDES` is off. Starting from a non-tidal initial condition means tides
  switch on at full amplitude.
- `DIURNAL_SRFLUX` is off, so the shortwave forcing must resolve the daily cycle
  (IFS 3-hourly fields do).
- `TIDE_START = 0` means the tidal phases in `moana_tides.nc` must be referenced
  to 2026-01-01 00:00 UTC.
