#!/usr/bin/env python
"""New Zealand - A Month of Currents, v3: one continuous drone flight over the surface-current run.

Brief: video/cinematic_breif.md (v3). Usage (moana_python; on Amarel: sbatch --exclude='halk[0001-0159]'
scripts/make_film_v3.slurm <the same arguments>):
    python misc_scripts/make_film_v3.py features            # eddies, corridor path, caption numbers -> video/film/v3/features.json
    python misc_scripts/make_film_v3.py preview 5           # mid-row still of row 5 of the shot list -> video/film/v3/previews/
    python misc_scripts/make_film_v3.py preview 5 --at 25   # the still 25 s into row 5
    python misc_scripts/make_film_v3.py preview 1 --hour 20 # the cold open starting at model hour 20 instead
    python misc_scripts/make_film_v3.py storyboard          # every still of STORYBOARD (in parallel), then video/film/v3/storyboard.png
    python misc_scripts/make_film_v3.py draft               # the whole film at half size, every 4th frame -> video/film/v3/draft.mp4
    python misc_scripts/make_film_v3.py render              # the film -> video/film/nz_currents_film_v3.mp4 (3840 x 2160, 24 fps)
    python misc_scripts/make_film_v3.py render --from 7     # resume from the checkpoint saved at the start of row 7

How it works
  Timeline. ROWS is the shot list. compile() turns it into one value per frame: model hour, camera (centre
  and width in model cells), the velocity field that drives the particles (hourly, 4-day running mean or
  31-day mean, blended over 3 s where it changes), the corridor highlight strength and the captions.
  Flights between chapters are crane-up / travel / crane-down moves; the apex width is chosen so that the
  picture moves about 4 px per frame.
  World. Particles live in model cell coordinates over the whole domain. The trail canvas rides with the
  camera at screen resolution plus a margin: it is shifted by whole pixels as the camera moves and
  resampled only while the zoom changes. Every frame the particles are advected (sub-steps <= 1 h, midpoint
  rule, drift exaggerated GAIN times), drawn as short lines (colour = SST, brightness = speed) and the
  canvas decays so that a 0.5 m/s particle trails TRAIL_PX pixels at any zoom and time rate. The frame is
  the canvas window on a dim SST fill; land is black. Text (PIL) stays inside the lower 15 % of the frame.
  The cross-section (row 11), the portrait ending (the LIC texture of animate_run_lic.py) and the credits are
  rendered apart and dissolved in.
"""
import json
import os
import pickle
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool

import contourpy
import imageio_ffmpeg
import matplotlib
import numpy as np
import xarray as xr
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter, uniform_filter1d

from run_figs_common import REPO, RUN, load_grid
from matplotlib.colors import LinearSegmentedColormap

from animate_run_lic import PLACES, TEMP_CMAP, TEMP_RANGE
from animate_run_particle import fields_at, hourly_loader, sample, splat, sst_rgb

AVG = "/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_avg.nc"     # daily means: 3-D fields, zeta
FILM = REPO / "video" / "film"
V3 = FILM / "v3"
FINAL = FILM / "nz_currents_film_v3.mp4"
W, H = 1920, 1080        # the design size: every pixel constant below is at 1080p and multiplied by `scale`
RENDER_SCALE = 2.0       # the film is rendered at 2 x the design size: 3840 x 2160 (4K UHD)
FPS = 24
GAIN = 3.0               # visual exaggeration of the drift, reduced so a particle never drifts more than DRIFT_H per frame
DRIFT_H = 1.0            # hours of (exaggerated) drift per frame at most: the particle video's look (4 x 0.25 h)
DENSITY = 1 / 120        # particles per pixel of ocean on the canvas, at least DENSITY_CELL per model cell
DENSITY_CELL = 0.15      # the particle video's density, so wide views are as busy as it
TRAIL_PX = 130           # trail length (px at 1080p) of a 0.5 m/s particle in the zoomed shots ...
TRAIL_CELLS = 9          # ... but never longer than this many model cells (the particle video: 36 px at 4 px/cell)
CELL_M = 4800            # typical cell size, only for the trail-length rule (the advection uses pm)
GAMMA = 1.2              # speed -> brightness curve
SPEED_MAX = 0.5          # m/s, full brightness
BASE = 0.12              # dim SST fill under the trails
LIFE = (150, 400)        # particle lifetime in frames at LIFE_DT hours per frame (the particle video) ...
LIFE_DT = 0.25           # ... and proportionally fewer frames when the clock runs faster, so the lifetime in model
                         #     hours never grows: long-lived particles gather on convergence lines and empty the rest
FADE = 20                # frames to fade a particle in and out
MARGIN = 0.15            # canvas margin around the window, fraction of the window
WARMUP = (120, 2400)     # frames advected before a preview or the first frame: at least, at most
FROZEN_DT = 0.25         # hours of drift per frame when model time is frozen (the ending)
BLEND_S = 3.0            # seconds over which a velocity field or the corridor highlight blends in or out
LABEL_FADE = 12          # frames
DISSOLVE_S = 1.0         # seconds, the dissolves into the cross-section and the ending
TARGET_PX = 4.0          # apparent motion (px/frame) a flight aims for at its apex
SIGMA_KM = 60.0          # corridor half-width (chapter 3)
N_HOURS = 745
TITLE = "New Zealand — A Month of Currents"
SEC_LON, SEC_LAT, SEC_DEPTH = (171.2, 172.25), -40.8, 300.0           # the cross-section
SEC_DAYS = (9, 15)                                                     # daily-mean indices: 10 to 16 January
SEC_PX_PER_KM, SEC_PX_PER_M, SEC_TOP = 1920 / 100, 1000 / 300, 40      # screen mapping of the section (brief)

FONT_DIR = matplotlib.get_data_path() + "/fonts/ttf/"
MONO = FONT_DIR + "DejaVuSansMono.ttf"
WHITE = (240, 240, 240)
BLUE_CMAP = LinearSegmentedColormap.from_list("blue", ["#0a1f5c", "#1e55c8", "#3aa0ff", "#9fd8ff"])   # the ending: one hue
BLUE_LUT = BLUE_CMAP(np.linspace(0, 1, 256))[:, :3]                   # navy (cold) to sky blue (warm), never white


def blue_rgb(sst):
    return BLUE_LUT[((np.clip(sst, *TEMP_RANGE) - TEMP_RANGE[0]) / np.ptp(TEMP_RANGE) * 255).astype(int)]

CAPTIONS = {   # key: (label line, caption text); {x} are filled from features()["numbers"]
    "title": (TITLE, ""),
    "1": ("Cook Strait", "The tide arrives at the two ends of the strait almost half a cycle apart. The sea-level difference "
          "drives currents through the Narrows that reach {strait_max:.1f} m/s in this simulation."),
    "2": ("New Zealand — surface currents, January 2026",
          "Moana ROMS, 5 km resolution, hourly output. Colour: sea surface temperature. Brightness: current speed."),
    "3a": ("North Cape eddy", "The first of three quasi-stationary anticyclones along the East Auckland Current. "
           "Sea level at its centre: {nc_anom:.2f} m above the surroundings."),
    "3b": ("East Auckland Current", "Subtropical water from the Tasman Front, flowing east past Northland at "
           "{eauc_speed:.1f} m/s. Currents shown are 4-day means; the corridor is highlighted."),
    "3c": ("East Cape eddy", "A persistent anticyclone off the Bay of Plenty, ~{ec_diam:.0f} km across, around which the "
           "current turns south at East Cape."),
    "3d": ("East Cape Current", "The continuation of the East Auckland Current down the east coast of the North Island, "
           "carrying the eddies with it. Mean speed {ecc_speed:.1f} m/s."),
    "3e": ("Wairarapa eddy", "The largest of the three, about 200 km across, east of Wellington. "
           "Water circles its rim at {w_rim:.1f} m/s."),
    "4": ("Subtropical Front — Chatham Rise", "Where the subtropical water from the north meets subantarctic water from "
          "the south. The Chatham Rise, a 1,000 km submarine ridge, holds the front in place. Surface temperature drops "
          "{stf_dT:.1f} °C across it; currents shown are the January mean."),
    "5": ("Cook Strait, 48 hours", "Four tidal cycles. The residual flow — what remains after flood and ebb cancel — "
          "runs {strait_dir} through the strait at {strait_resid:.2f} m/s."),
    "6": ("Kahurangi upwelling", "South-westerly winds push the surface layer offshore; water from 50–100 m rises along "
          "the shelf to replace it, lifting the 14 °C isotherm by {iso_lift:.0f} m on 13 January. "
          "Vertical scale exaggerated {exag:.0f}×."),
    "7": ("Southland Current", "Despite its name, mostly subtropical water that has rounded the South Island. It follows "
          "the shelf edge north-east within about 50 km of the coast at {southland_speed:.1f} m/s, to the Chatham Rise."),
    "8": ("Subantarctic Front", "The northern edge of the Antarctic Circumpolar Current, steered by the Campbell Plateau "
          "and the Bounty Trough. January mean speed {saf_speed:.1f} m/s — the strongest sustained flow in the model domain."),
    "9": ("1–31 January 2026", "Mesoscale eddies 100–200 km across turn over in days to weeks; the tide, in hours. "
          "745 hourly fields in 25 seconds."),
}
CREDITS = [["Moana 2.0", "ROMS free run · surface currents and SST, 1–31 January 2026"],
           ["Particle trails advected by the modelled surface currents."],
           ["Special thanks to John Wilkin, Julia Levin, Eli Hunter, Youstina Elzahaby."],
           ["Nikki Nikolova & Suman Shekhar", "Rutgers University Ocean Modeling Group · 2026"]]
CREDITS_PT = {(0, 0): 40}   # (group, line): font size in pt at 1080p where it is not the default (22 title, 18 sub-line)
EDDY_BOXES = {"north_cape": (172.0, 176.0, -35.5, -33.0), "east_cape": (176.0, 179.5, -38.5, -36.0),
              "wairarapa": (176.0, 180.0, -42.0, -39.5)}
WAYPOINTS = [(172.6, -34.0), (174.0, -34.4), (175.2, -35.0), (176.3, -35.6), (177.5, -36.2), (178.4, -37.0),   # the EAUC
             (178.7, -37.9), (178.5, -39.0), (178.0, -40.0), (178.3, -41.0), (179.0, -42.0), (179.5, -43.0), (180.5, -43.3)]
NARROWS = (174.0, 175.0, -41.6, -41.0)                                # lon0, lon1, lat0, lat1: the Cook Strait Narrows

# The shot list (brief, "Shot list"). cam = ("box", lon0, lon1, lat0, lat1): the 16:9 window holding the box;
# ("centre", lon, lat, width in degrees); ("wide", lat of the top or bottom edge, "top" | "bottom" | "centre"):
# the domain's full width. rate = model hours per frame; hours = model hours over the row; "ramp" = reach h 744.
ROWS = [
    dict(name="cold_open", kind="hold", seconds=20, rate=0.06, cam=("box", 173.2, 176.0, -41.9, -40.6), caption="1", title=True),
    dict(name="flight_to_the_wide", kind="flight", seconds=10, rate=0.08),
    dict(name="the_wide", kind="hold", seconds=30, rate=0.05, cam=("wide", -33.5, "top"), cam_end=("wide", -48.0, "bottom"),
         caption="2", labels=True, key=True),
    dict(name="flight_to_tasman_front", kind="flight", seconds=6, rate=0.15, field="4day"),
    dict(name="eauc", kind="eauc", seconds=75, rate=0.045, field="4day", corridor=True),
    dict(name="collision_zone", kind="hold", seconds=25, rate=0.045, cam=("centre", 179.0, -43.75, 9.0),
         cam_end=("centre", 180.5, -43.75, 9.0), field="mean", caption="4"),
    dict(name="flight_to_cook_strait", kind="flight", seconds=7, rate=0.045, field="hourly"),
    dict(name="cook_strait_48h", kind="hold", seconds=30, hours=48, cam=("box", 172.5, 176.5, -42.5, -40.0), caption="5"),
    dict(name="flight_to_kahurangi", kind="flight", seconds=4, rate=0.06),
    dict(name="kahurangi_surface", kind="hold", seconds=8, rate=0.12, cam=("box", 171.0, 174.0, -41.5, -40.0), section_line=True),
    dict(name="kahurangi_section", kind="section", seconds=17, rate=0.12, caption="6"),
    dict(name="flight_to_foveaux", kind="flight", seconds=7, rate=0.15),
    dict(name="southland_current", kind="hold", seconds=20, hours=80, cam=("box", 166.0, 172.0, -48.0, -44.0), push=0.9, caption="7"),
    dict(name="flight_to_campbell_plateau", kind="flight", seconds=6, rate=0.14),
    dict(name="subantarctic_front", kind="hold", seconds=20, hours=100, cam=("centre", 180.0, -49.0, 10.0),
         cam_end=("centre", 181.5, -48.2, 10.0), caption="8"),
    dict(name="flight_to_the_month", kind="flight", seconds=8, rate="ramp"),
    dict(name="the_month", kind="month", seconds=28, rewind=3, cam=("wide", -41.5, "centre"), caption="9", key=True),
    dict(name="ending", kind="ending", seconds=11),
    dict(name="credits", kind="credits", seconds=10),
]
# Row 5 (eauc), per the brief: holds on the three eddies, follows along the corridor, then the turn to the rise.
EAUC_SEGMENTS = [("hold", "north_cape", 10, "3a"), ("follow", "east_cape", 10, "3b"), ("hold", "east_cape", 10, "3c"),
                 ("follow", "wairarapa", 12, "3d"), ("hold", "wairarapa", 10, "3e"), ("follow", "rise", 8, None),
                 ("turn", "collision_zone", 15, None)]
RISE_POINT = (178.5, -43.4)
EDDY_WIDTH_DEG = 4.0
FRAME_TOP_LAT = -33.3    # keep the eddy framing south of the northern nudging zone (brief, working notes)

# The stills of the storyboard: (row index, seconds into the row or None for the middle, cold-open hour or None).
STORYBOARD = [(0, None, None), (0, None, "cand1"), (0, None, "cand2"), (1, None, None), (2, None, None), (3, None, None),
              (4, 5, None), (4, 25, None), (4, 45, None), (4, 68, None), (5, None, None), (6, None, None), (7, None, None),
              (8, None, None), (9, 7.5, None), (10, None, None), (11, None, None), (12, None, None), (13, None, None),
              (14, None, None), (15, None, None), (16, 15, None), (17, 6, None), (18, 6, None)]


# ----------------------------------------------------------------- grid ---

G = load_grid()
OCEAN = G.mask_rho.values == 1
OCEANF = OCEAN.astype(np.float32)
PM = G.pm.values
ANGLE = G.angle.values
HDEP = G.h.values
NY, NX = OCEAN.shape
LON1D, LAT1D = G.lon_rho.values[0], G.lat_rho.values[:, 0]      # lon depends on i only, lat on j only (checked)
DLON = float(LON1D[1] - LON1D[0])
WET_J, WET_I = np.nonzero(OCEAN)


def to_cells(lon, lat):
    """Cell coordinates (x along columns, y along rows, cell centres at integers) of a longitude and latitude."""
    return np.interp(lon, LON1D, np.arange(NX)), np.interp(lat, LAT1D, np.arange(NY))


def to_lonlat(x, y):
    return np.interp(x, np.arange(NX), LON1D), np.interp(y, np.arange(NY), LAT1D)


def km_from(lon, lat, lon0, lat0):
    """Distance in km of (lon, lat) arrays from a point."""
    return np.hypot((lon - lon0) * 111.32 * np.cos(np.radians(lat0)), (lat - lat0) * 111.32)


def smooth(s):
    """Smoothstep ease: the camera starts and stops with zero speed (the pacing of the approved draft)."""
    return s * s * (3 - 2 * s)


def u_to_rho(u):
    r = np.empty(u.shape[:-1] + (u.shape[-1] + 1,), np.float32)
    r[..., 1:-1] = 0.5 * (u[..., :-1] + u[..., 1:])
    r[..., 0], r[..., -1] = u[..., 0], u[..., -1]
    return r


def v_to_rho(v):
    r = np.empty(v.shape[:-2] + (v.shape[-2] + 1, v.shape[-1]), np.float32)
    r[..., 1:-1, :] = 0.5 * (v[..., :-1, :] + v[..., 1:, :])
    r[..., 0, :], r[..., -1, :] = v[..., 0, :], v[..., -1, :]
    return r


def daily_surface(avg):
    """East and north surface velocity of each daily mean (31, NY, NX), 0 on land."""
    u = u_to_rho(np.nan_to_num(avg.u.isel(s_rho=-1).values))
    v = v_to_rho(np.nan_to_num(avg.v.isel(s_rho=-1).values))
    ue = u * np.cos(ANGLE) - v * np.sin(ANGLE)
    vn = u * np.sin(ANGLE) + v * np.cos(ANGLE)
    return np.where(OCEAN, ue, 0).astype(np.float32), np.where(OCEAN, vn, 0).astype(np.float32)


# ------------------------------------------------------------- features ---

def features():
    """Eddy centres, the corridor path, the cold-open hour and the caption numbers (cached in features.json)."""
    path = V3 / "features.json"
    if path.exists():
        return json.load(open(path))
    V3.mkdir(parents=True, exist_ok=True)
    avg = xr.open_dataset(AVG)
    ue, vn = daily_surface(avg)
    um, vm = ue.mean(0), vn.mean(0)
    sp = np.where(OCEAN, np.hypot(um, vm), np.nan)
    zeta = gaussian_filter(np.nan_to_num(avg.zeta.mean("ocean_time").values), 2)
    sstm = avg.temp.isel(s_rho=-1).mean("ocean_time").values
    LON, LAT = G.lon_rho.values, G.lat_rho.values

    def in_box(b):
        return OCEAN & (LON > b[0]) & (LON < b[1]) & (LAT > b[2]) & (LAT < b[3])

    vort = gaussian_filter(np.gradient(vm, axis=1) * PM - np.gradient(um, axis=0) * G.pn.values, 3)   # dv/dx - du/dy
    eddies = {}
    for name, box in EDDY_BOXES.items():
        inner = in_box((box[0] + 0.3, box[1] - 0.3, max(box[2], -90), min(box[3], FRAME_TOP_LAT)))
        highs = inner & (zeta == maximum_filter(zeta, 25))              # local highs of the smoothed 31-day mean zeta
        cand = []
        for j, i in zip(*np.nonzero(highs)):
            ring = OCEAN & (np.abs(km_from(LON, LAT, LON[j, i], LAT[j, i]) - 150) < 10)
            cand.append((zeta[j, i] - np.nanmean(zeta[ring]), j, i))
        closed = bool(cand)
        if closed:
            _, j, i = max(cand)                                       # the strongest closed high
        else:                                                         # none: the strongest anticyclone (positive vorticity in the SH)
            j, i = np.unravel_index(np.argmax(np.where(inner, vort, -np.inf)), vort.shape)
        lon0, lat0 = float(LON[j, i]), float(LAT[j, i])
        d = km_from(LON, LAT, lon0, lat0)
        rings = [(r, np.nanmean(sp[OCEAN & (np.abs(d - r) < 10)])) for r in range(30, 201, 10)]
        r_rim, rim_speed = max(rings, key=lambda p: p[1])
        ring_zeta = np.nanmean(zeta[OCEAN & (np.abs(d - 150) < 10)])
        eddies[name] = dict(lon=lon0, lat=lat0, anomaly=float(zeta[j, i] - ring_zeta), diameter_km=2 * r_rim,
                            rim_speed=float(rim_speed), closed=closed)

    pts = []                                                          # the corridor: waypoints snapped to the speed ridge
    for lon0, lat0 in WAYPOINTS:
        near = np.where(km_from(LON, LAT, lon0, lat0) < 40, sp, np.nan)
        j, i = np.unravel_index(np.nanargmax(near), near.shape)
        pts.append((float(LON[j, i]), float(LAT[j, i])))
    pts = np.array(pts)
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    dense = np.column_stack([np.interp(np.linspace(0, seg[-1], 120), seg, pts[:, k]) for k in range(2)])
    dense = uniform_filter1d(dense, 9, axis=0, mode="nearest")[::3]  # smoothed, ~40 points
    path_pts = [(float(a), float(b)) for a, b in dense]

    ds = xr.open_dataset(RUN)                                         # the Narrows: hourly maximum and residual
    jb, ib = np.where(in_box(NARROWS))
    sel = dict(s_rho=-1, eta_rho=slice(jb.min(), jb.max() + 1), xi_rho=slice(ib.min(), ib.max() + 1))
    ub = np.nan_to_num(ds.u_eastward.isel(**sel).values)
    vb = np.nan_to_num(ds.v_northward.isel(**sel).values)
    spb = np.hypot(ub, vb).max(axis=(1, 2))                           # (745,)
    first48 = spb[:49]
    peaks = [k for k in range(1, 48) if first48[k] >= first48[k - 1] and first48[k] >= first48[k + 1]]
    peaks = sorted(peaks, key=lambda k: -first48[k])[:3]
    resid = (um[in_box(NARROWS)] * np.sin(np.radians(135)) + vm[in_box(NARROWS)] * np.cos(np.radians(135))).mean()

    def box_max(b):
        return float(np.nanmax(sp[in_box(b)]))

    j = int(np.argmin(np.abs(LAT1D - SEC_LAT)))                       # the 14 degC isotherm at 171.9 E, days 10 and 13
    i = int(np.argmin(np.abs(LON1D - 171.9)))
    z = z_levels(HDEP[j, i], avg.s_rho.values, avg.Cs_r.values, float(avg.hc))
    iso = []
    for d in (9, 12):
        t = avg.temp.isel(ocean_time=d, eta_rho=j, xi_rho=i).values
        iso.append(float(np.interp(14.0, t, -z)))                    # t increases upward, -z = depth
    numbers = dict(
        strait_max=float(spb.max()), strait_resid=float(abs(resid)), strait_dir="south-east" if resid > 0 else "north-west",
        nc_anom=eddies["north_cape"]["anomaly"], eauc_speed=box_max((172.5, 177.0, -36.5, -34.0)),
        ec_diam=eddies["east_cape"]["diameter_km"], ecc_speed=box_max((177.5, 179.5, -40.5, -37.5)),
        w_rim=eddies["wairarapa"]["rim_speed"],
        stf_dT=float(np.nanmean(sstm[OCEAN & (np.abs(LAT + 42.5) < 0.25) & (LON > 175) & (LON < 180)])
                     - np.nanmean(sstm[OCEAN & (np.abs(LAT + 44.5) < 0.25) & (LON > 175) & (LON < 180)])),
        iso_lift=iso[0] - iso[1], exag=SEC_PX_PER_M / (SEC_PX_PER_KM / 1000),
        southland_speed=box_max((170.0, 172.0, -46.5, -45.0)), saf_speed=box_max((175.0, 185.0, -51.5, -46.5)))
    feat = dict(eddies=eddies, path=path_pts, cold_open_hour=max(peaks[0] - 3, 0), cold_open_candidates=peaks,
                strait_hourly_max_hour=int(np.argmax(spb)), numbers=numbers)
    json.dump(feat, open(path, "w"), indent=1)
    json.dump(numbers, open(V3 / "caption_numbers.json", "w"), indent=1)
    print(json.dumps(feat, indent=1))
    return feat


def z_levels(h, s, cs, hc):
    """Depths (negative) of the s-levels for bottom depth h (Vtransform 2, zeta neglected)."""
    return h * (hc * s + h * cs) / (hc + h)


def corridor_weight(path_pts):
    """exp(-d^2 / 2 sigma^2) on the grid, d the distance (km) from the corridor polyline."""
    LON, LAT = G.lon_rho.values, G.lat_rho.values
    kx, ky = 111.32 * np.cos(np.radians(-38.0)), 111.32
    px, py = LON * kx, LAT * ky
    P = np.array(path_pts) * [kx, ky]
    d2 = np.full(LON.shape, np.inf)
    for a, b in zip(P[:-1], P[1:]):
        ab = b - a
        t = np.clip(((px - a[0]) * ab[0] + (py - a[1]) * ab[1]) / (ab @ ab), 0, 1)
        d2 = np.minimum(d2, (px - a[0] - t * ab[0]) ** 2 + (py - a[1] - t * ab[1]) ** 2)
    return np.exp(-d2 / (2 * SIGMA_KM ** 2))


# -------------------------------------------------------------- timeline ---

def cam_cells(spec, asp=H / W):
    """(cx, cy, width) in cells of a camera spec."""
    kind = spec[0]
    if kind == "box":
        x0, y0 = to_cells(spec[1], spec[3])
        x1, y1 = to_cells(spec[2], spec[4])
        return (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, (y1 - y0) / asp)
    if kind == "centre":
        cx, cy = to_cells(spec[1], spec[2])
        return float(cx), float(cy), spec[3] / DLON
    w = float(NX)                                                     # "wide": the domain's full width
    y = float(to_cells(170.0, spec[1])[1])
    cy = {"top": y - w * asp / 2, "bottom": y + w * asp / 2, "centre": y}[spec[2]]
    return (NX - 1) / 2, cy, w


def polyline_param(pts):
    pts = np.asarray(pts, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    return pts, s


def flight(c0, c1, n, via=()):
    """Crane up, travel, crane down from camera c0 to c1 over n frames, the centre following `via` (cells).

    The apex width is the one at which the travel moves about TARGET_PX per frame (never wider than the domain).
    """
    pts, s = polyline_param([c0[:2], *via, c1[:2]])
    u = np.arange(1, n + 1) / n
    along = smooth(u) * s[-1]
    cx, cy = (np.interp(along, s, pts[:, k]) for k in range(2))
    w_apex = min(max(W * 1.5 * s[-1] / (TARGET_PX * n), 1.5 * max(c0[2], c1[2])), NX)
    lw0, lw1 = np.log(c0[2]), np.log(c1[2])
    lw_lin = lw0 + (lw1 - lw0) * smooth(u)                            # the zoom from start to end ...
    bump = np.log(w_apex) - (lw0 + lw1) / 2                           # ... plus a bell up to the apex at mid-flight
    return cx, cy, np.minimum(np.exp(lw_lin + max(bump, 0) * np.sin(np.pi * u) ** 2), NX)


def hold(c0, c1, n):
    s = smooth(np.arange(1, n + 1) / n)
    return tuple(np.asarray(a) + (np.asarray(b) - np.asarray(a)) * s for a, b in zip(c0, c1))


def eddy_camera(feat, name):
    e = feat["eddies"][name]
    cx, cy, w = cam_cells(("centre", e["lon"], e["lat"], EDDY_WIDTH_DEG))
    top = to_cells(170.0, FRAME_TOP_LAT)[1]
    return cx, min(cy, top - w * H / W / 2), w                        # frame top no further north than FRAME_TOP_LAT


def path_between(feat, a, b):
    """Corridor points (cells) between the projections of cameras a and b onto the path."""
    P = np.array([to_cells(lon, lat) for lon, lat in feat["path"]])
    ia, ib = (int(np.argmin(np.hypot(*(P - np.array(c[:2])).T))) for c in (a, b))
    return [tuple(p) for p in P[ia + 1:ib]] if ib > ia else []


def eauc_camera(feat, n_total):
    """Camera of row 5 and its caption schedule [(frame0, frame1, key)] relative to the row."""
    cams, caps, f = [], [], 0
    cur = eddy_camera(feat, "north_cape")
    rise = cam_cells(("centre", *RISE_POINT, 6.0))
    for kind, target, seconds, key in EAUC_SEGMENTS:
        n = seconds * FPS
        if kind == "hold":
            cur = eddy_camera(feat, target)
            seg = tuple(np.full(n, v) for v in cur)
        else:
            nxt = {"rise": rise, "collision_zone": cam_cells(ROWS[5]["cam"])}.get(target) or eddy_camera(feat, target)
            seg = flight(cur, nxt, n, via=path_between(feat, cur, nxt) if kind == "follow" else ())
            cur = nxt
        cams.append(seg)
        if key:
            caps.append((f, f + n, key))
        f += n
    assert f == n_total, (f, n_total)
    return [np.concatenate([c[k] for c in cams]) for k in range(3)], caps


def row_start_camera(r, feat):
    row = ROWS[r]
    if row["kind"] == "eauc":
        return eddy_camera(feat, "north_cape")
    return cam_cells(row["cam"])


def compile(feat, cold_open_hour=None):
    """Per-frame arrays of the whole film: hour T, camera CX, CY, WD (cells), field weights FW, corridor CORR, row."""
    FIELDS = {"hourly": 0, "4day": 1, "mean": 2}
    T, CX, CY, WD, FI, CO, ROW = [], [], [], [], [], [], []
    starts, caps, extras = [], [], {}
    t = feat["cold_open_hour"] if cold_open_hour is None else cold_open_hour
    cam = None
    field, corridor = "hourly", False
    for r, row in enumerate(ROWS):
        n = row["seconds"] * FPS
        starts.append(sum(len(a) for a in T))
        f0 = starts[-1]
        if row["kind"] in ("ending", "credits"):
            times = np.full(n, 744.0)
        elif row["kind"] == "month":
            m = row["rewind"] * FPS
            times = np.r_[np.linspace(744, 0, m + 1)[1:], np.linspace(0, 744, n - m + 1)[1:]]
        elif row.get("rate") == "ramp":
            r0 = T[-1][-1] - T[-1][-2]
            sm = smooth(np.arange(1, n + 1) / n)
            r1 = (744 - t - r0 * n) / sm.sum() + r0
            times = t + np.cumsum(r0 + (r1 - r0) * sm)
        elif "hours" in row:
            times = t + row["hours"] * np.arange(1, n + 1) / n
        else:
            times = t + row["rate"] * np.arange(1, n + 1)
        t = float(times[-1])

        if row["kind"] in ("hold", "month"):
            c0 = cam_cells(row["cam"])
            c1 = cam_cells(row.get("cam_end", row["cam"]))
            if "push" in row:
                c1 = (c1[0], c1[1], c1[2] * row["push"])
            cx, cy, wd = hold(c0, c1, n)
        elif row["kind"] == "flight":
            cx, cy, wd = flight(cam, row_start_camera(r + 1, feat), n)
        elif row["kind"] == "eauc":
            (cx, cy, wd), segs = eauc_camera(feat, n)
            caps += [(f0 + a, f0 + b, key) for a, b, key in segs]
        else:                                                         # section, ending, credits: the world holds
            cx, cy, wd = (np.full(n, v) for v in cam)
        cam = (float(cx[-1]), float(cy[-1]), float(wd[-1]))
        field = row.get("field", field)
        corridor = row.get("corridor", False)
        if row.get("caption"):
            a = f0 + (row["rewind"] * FPS if row["kind"] == "month" else 0)
            if row.get("title"):
                caps.append((f0 + 4 * FPS, f0 + 10 * FPS, "title"))
                a = f0 + 11 * FPS
            caps.append((a, f0 + n, row["caption"]))
        T.append(times), CX.append(cx), CY.append(cy), WD.append(wd)
        FI.append(np.full(n, FIELDS[field])), CO.append(np.full(n, float(corridor))), ROW.append(np.full(n, r))
    T, CX, CY, WD, FI, CO, ROW = (np.concatenate(a) for a in (T, CX, CY, WD, FI, CO, ROW))
    WD = np.minimum(WD, NX)                                           # the picture never leaves the domain:
    CX = np.clip(CX, WD / 2 - 0.5, NX - 0.5 - WD / 2)                 # nothing black but land
    CY = np.clip(CY, WD * H / W / 2 - 0.5, NY - 0.5 - WD * H / W / 2)
    N = T.size
    m = int(BLEND_S * FPS)
    FW = np.eye(3)[FI]                                                # field weights, blended over BLEND_S at a change
    CORR = CO.copy()
    for f in range(1, N):
        if FI[f] != FI[f - 1]:
            s = np.arange(1, m + 1)[:, None] / m
            FW[f:f + m] = np.eye(3)[FI[f - 1]] * (1 - s) + np.eye(3)[FI[f]] * s
        if CO[f] != CO[f - 1]:
            CORR[f:f + m] = CO[f - 1] + (CO[f] - CO[f - 1]) * np.arange(1, m + 1) / m
    starts.append(N)
    tl = dict(T=T, CX=CX, CY=CY, WD=WD, FW=FW, CORR=CORR, ROW=ROW.astype(int), starts=starts, caps=caps)
    tl["label_entry"] = label_entries(tl)
    return tl


def label_entries(tl):
    """First frame of row 3 (the wide) at which each place label is inside the picture."""
    f0, f1 = tl["starts"][2], tl["starts"][3]
    out = {}
    for name, (lon, lat, _) in PLACES.items():
        x, y = to_cells(lon, lat)
        inside = (np.abs(x - tl["CX"][f0:f1]) < tl["WD"][f0:f1] / 2) & (np.abs(y - tl["CY"][f0:f1]) < tl["WD"][f0:f1] * H / W / 2)
        if inside.any():
            out[name] = f0 + int(np.argmax(inside))
    return out


def motion_report(tl):
    """Apparent motion per frame (px at 1080p) of each row: the check the brief asks for."""
    ppc = W / tl["WD"]
    dx = np.diff(tl["CX"]) * ppc[1:]
    dy = np.diff(tl["CY"]) * ppc[1:]
    dz = np.abs(np.diff(np.log(tl["WD"]))) * W / 2
    pan, zoom = np.r_[0, np.hypot(dx, dy)], np.r_[0, dz]
    lines = ["row name                          length   model hours        width (deg)      apex   pan  zoom (px/frame, max)"]
    for r, row in enumerate(ROWS):
        a, b = tl["starts"][r], tl["starts"][r + 1]
        lines.append(f"{r + 1:2d} {row['name']:28s} {(b - a) / FPS:5.1f} s  h {tl['T'][a]:6.1f} -> {tl['T'][b - 1]:6.1f}"
                     f"  {tl['WD'][a] * DLON:5.1f} -> {tl['WD'][b - 1] * DLON:5.1f}  {tl['WD'][a:b].max() * DLON:5.1f}"
                     f"  {pan[a:b].max():4.1f}  {zoom[a:b].max():4.1f}")
    return "\n".join(lines)


# ----------------------------------------------------------------- world ---

def gain_for(dt):
    """Drift exaggeration of a frame: GAIN, reduced when the clock runs fast so the drift stays <= DRIFT_H per frame."""
    return float(np.clip(DRIFT_H / max(abs(dt), 1e-9), 1.0, GAIN))


def interp_grid(a, xq, yq, mode):
    """a[y, x(, c)] bilinearly interpolated on the grid of query columns xq and rows yq (as map_coordinates, order 1,
    but separable: a 4K frame in a fraction of a second). "nearest" clamps to the edge, "constant" is zero outside."""
    def weights(q, n):
        if mode == "nearest":
            q = np.clip(q, 0, n - 1)
        i0 = np.floor(q).astype(int)
        f = q - i0
        inside = (q >= 0) & (q <= n - 1)                              # "constant": zero beyond the edge, as map_coordinates
        w0 = np.where(inside & (i0 < n), 1 - f, 0.0)
        w1 = np.where(inside & (i0 + 1 < n), f, 0.0)
        return np.clip(i0, 0, n - 1), np.clip(i0 + 1, 0, n - 1), w0, w1
    j0, j1, wy0, wy1 = weights(np.asarray(yq, float), a.shape[0])
    i0, i1, wx0, wx1 = weights(np.asarray(xq, float), a.shape[1])
    tall = (-1,) + (1,) * (a.ndim - 1)
    wide = (1, -1) + (1,) * (a.ndim - 2)
    rows = a[j0] * wy0.reshape(tall) + a[j1] * wy1.reshape(tall)
    return rows[:, i0] * wx0.reshape(wide) + rows[:, i1] * wx1.reshape(wide)


def decay_for(dt, ppc, scale):
    """Canvas persistence per frame giving a 0.5 m/s particle a trail of TRAIL_PX pixels, at most TRAIL_CELLS cells."""
    px_per_frame = 0.5 * gain_for(dt) * 3600 * abs(dt) / CELL_M * ppc
    trail = min(TRAIL_PX * scale, TRAIL_CELLS * ppc)
    return float(np.clip(1 - px_per_frame / trail, 0.3, 0.999))


class Fields:
    """u, v, sst (model grid) at hour t for field weights w = (hourly, 4-day mean, 31-day mean)."""

    def __init__(self):
        self.hourly = hourly_loader(xr.open_dataset(RUN), OCEAN)
        ue, vn = daily_surface(xr.open_dataset(AVG))
        self.u4 = uniform_filter1d(ue, 4, axis=0, mode="nearest")
        self.v4 = uniform_filter1d(vn, 4, axis=0, mode="nearest")
        self.um, self.vm = ue.mean(0), vn.mean(0)

    def __call__(self, t, w=(1, 0, 0)):
        t = float(np.clip(t, 0, N_HOURS - 1))
        u, v, sst = fields_at(self.hourly, t, N_HOURS)
        if w[1] > 0 or w[2] > 0:
            d = np.clip((t - 12) / 24, 0, 30)
            k = min(int(d), 29)
            f = d - k
            u4, v4 = (1 - f) * self.u4[k] + f * self.u4[k + 1], (1 - f) * self.v4[k] + f * self.v4[k + 1]
            u = w[0] * u + w[1] * u4 + w[2] * self.um
            v = w[0] * v + w[1] * v4 + w[2] * self.vm
        return u, v, sst


class World:
    """Particles in cell coordinates and a trail canvas that rides with the camera."""

    def __init__(self, mw, mh, rng, scale=1.0, mono=False, wcorr=None):
        self.mw, self.mh, self.rng, self.scale, self.mono, self.wcorr = mw, mh, rng, scale, mono, wcorr
        self.cw, self.ch = int(round(mw * (1 + 2 * MARGIN))), int(round(mh * (1 + 2 * MARGIN)))
        self.canvas = np.zeros((self.ch, self.cw, 3))
        self.ppc = None
        self.x = self.y = np.empty(0)
        self.age = self.life = np.empty(0, int)
        self.strength = 0.0                                           # corridor highlight
        self.dt = LIFE_DT                                             # hours per frame of the current row

    def set_camera(self, cx, cy, ppc):
        """Move the canvas with the camera: whole-pixel shifts, or a resample when the zoom changes."""
        ox, oy = int(np.floor(cx * ppc - self.cw / 2)), int(np.floor(cy * ppc - self.ch / 2))
        if self.ppc is not None and not np.isclose(ppc, self.ppc, rtol=1e-9):
            px = (ox + np.arange(self.cw) + 0.5) / ppc * self.ppc - self.ox - 0.5   # old canvas coordinates of the new pixels
            py = (oy + np.arange(self.ch) + 0.5) / ppc * self.ppc - self.oy - 0.5
            self.canvas = interp_grid(self.canvas, px, py, "constant")
        elif self.ppc is not None and (ox != self.ox or oy != self.oy):
            dx, dy = ox - self.ox, oy - self.oy
            moved = np.zeros_like(self.canvas)
            ax, bx, ay, by = max(dx, 0), max(-dx, 0), max(dy, 0), max(-dy, 0)
            if ax + bx < self.cw and ay + by < self.ch:
                moved[by:self.ch - ay, bx:self.cw - ax] = self.canvas[ay:self.ch - by, ax:self.cw - bx]
            self.canvas = moved
        first = self.ppc is None
        self.ppc, self.ox, self.oy, self.cx, self.cy = ppc, ox, oy, cx, cy
        self.bounds = (ox / ppc, (ox + self.cw) / ppc, oy / ppc, (oy + self.ch) / ppc)
        x0, x1, y0, y1 = self.bounds
        inside = (WET_I >= x0) & (WET_I <= x1) & (WET_J >= y0) & (WET_J <= y1)
        self.wet_j, self.wet_i = WET_J[inside], WET_I[inside]
        self.target = int(max(DENSITY * ppc ** 2, DENSITY_CELL) * self.wet_j.size)
        self.cull((self.x >= x0) & (self.x <= x1) & (self.y >= y0) & (self.y <= y1))
        self.topup(stagger=first)

    def cull(self, keep):
        self.x, self.y, self.age, self.life = self.x[keep], self.y[keep], self.age[keep], self.life[keep]

    def topup(self, stagger=False):
        """Spawn up to the target count; mark random extras (after a zoom-in) to fade out."""
        m = self.target - self.x.size
        if m > 0 and self.wet_j.size:
            self.spawn(m, stagger)
        elif m < -0.1 * self.target:
            extra = self.rng.choice(self.x.size, -m, replace=False)
            self.life[extra] = np.minimum(self.life[extra], self.age[extra] + FADE)

    def life_frames(self, m):
        """Lifetimes in frames: LIFE at LIFE_DT hours per frame, shrunk for faster clocks, never under 2 FADE."""
        f = min(1.0, LIFE_DT / max(abs(self.dt), 1e-9))
        return np.maximum((self.rng.integers(LIFE[0], LIFE[1], m) * f).astype(int), 2 * FADE + 5)

    def spawn(self, m, stagger=False):
        c = self.strength
        if c > 0 and self.wcorr is not None:
            w = self.wcorr[self.wet_j, self.wet_i]
            p = (1 - c) + c * (0.3 + 0.7 * w)
            idx = self.rng.choice(self.wet_j.size, m, p=p / p.sum())
            life = (self.life_frames(m) * (1 - 0.6 * c * (1 - w[idx]))).astype(int)
        else:
            idx = self.rng.integers(self.wet_j.size, size=m)
            life = self.life_frames(m)
        self.x = np.r_[self.x, self.wet_i[idx] + self.rng.random(m) - 0.5]
        self.y = np.r_[self.y, self.wet_j[idx] + self.rng.random(m) - 0.5]
        self.age = np.r_[self.age, self.rng.integers(0, LIFE[1], m) if stagger else np.zeros(m, int)]
        self.life = np.r_[self.life, life]

    def advance(self, t0, dt, field, fw=(1, 0, 0), strength=0.0):
        """Carry the particles dt model hours from hour t0 (sub-steps <= 1 h), drawing each step on the canvas."""
        self.strength, self.dt = strength, dt
        self.canvas *= decay_for(dt, self.ppc, self.scale)
        nsub = max(1, int(np.ceil(abs(dt))))
        x0, x1, y0, y1 = self.bounds
        gain = gain_for(dt)
        for s in range(nsub):
            u, v, sst = field(t0 + s * dt / nsub, fw)
            x, y = self.x, self.y
            k = sample(PM, x, y) * 3600 * dt / nsub * gain            # m/s -> cells per sub-step
            vx, vy = sample(u, x, y) * k, sample(v, x, y) * k
            xm, ym = x + 0.5 * vx, y + 0.5 * vy
            xn, yn = x + sample(u, xm, ym) * k, y + sample(v, xm, ym) * k
            ii, jj = np.clip(np.rint(xn).astype(int), 0, NX - 1), np.clip(np.rint(yn).astype(int), 0, NY - 1)
            alive = OCEAN[jj, ii] & (xn >= x0) & (xn <= x1) & (yn >= y0) & (yn <= y1) & (self.age < self.life)
            speed = np.hypot(sample(u, x[alive], y[alive]), sample(v, x[alive], y[alive]))
            fade = np.minimum(self.age / FADE, (self.life - self.age) / FADE).clip(0, 1)[alive]
            amp = np.clip(speed / SPEED_MAX, 0, 1) ** GAMMA * fade
            rgb = (blue_rgb if self.mono else sst_rgb)(sample(sst, x[alive], y[alive]))
            if strength > 0 and self.wcorr is not None:               # the corridor: dim and grey outside it
                k2 = strength * (1 - sample(self.wcorr, x[alive], y[alive]))
                amp = amp * (1 - 0.75 * k2)
                lum = rgb @ [0.3, 0.59, 0.11]
                rgb = rgb * (1 - k2)[:, None] + (lum * k2)[:, None]
            splat(self.canvas, x[alive] * self.ppc - self.ox - 0.5, y[alive] * self.ppc - self.oy - 0.5,
                  xn[alive] * self.ppc - self.ox - 0.5, yn[alive] * self.ppc - self.oy - 0.5, rgb, amp)
            self.x, self.y = xn, yn
            self.cull(alive)
            self.topup()
        self.age = self.age + 1
        return sst

    def rewind(self):
        """The 3 s rewind: nothing moves, the trails fade."""
        self.canvas *= 0.9
        self.age = self.age + 1

    def view(self, sst, base=BASE):
        """The picture: the canvas window on the dim SST fill, land black; uint8 (mh, mw, 3), north up."""
        xw = self.cx + (np.arange(self.mw) + 0.5 - self.mw / 2) / self.ppc
        yw = self.cy + (self.mh / 2 - np.arange(self.mh) - 0.5) / self.ppc
        trails = interp_grid(self.canvas, xw * self.ppc - self.ox - 0.5, yw * self.ppc - self.oy - 0.5, "constant")
        trails = 1 - np.exp(-trails)
        img = trails if self.mono else trails + 0.15 * np.clip(trails.sum(-1) - 2.4, 0, None)[..., None]
        if base > 0:
            img += base * sst_rgb(interp_grid(sst, xw, yw, "nearest")).reshape(img.shape)
        img[interp_grid(OCEANF, xw, yw, "constant") <= 0.5] = 0
        return (np.clip(img, 0, 1) * 255).astype(np.uint8)

    def to_px(self, lon, lat):
        """Screen position of a longitude and latitude."""
        x, y = to_cells(lon, lat)
        return (x - self.cx) * self.ppc + self.mw / 2, self.mh / 2 - (y - self.cy) * self.ppc

    def save(self, path):
        np.savez(path, canvas=self.canvas, x=self.x, y=self.y, age=self.age, life=self.life,
                 cam=[self.cx, self.cy, self.ppc], rng=np.frombuffer(pickle.dumps(self.rng.bit_generator.state), np.uint8))

    def load(self, path):
        d = np.load(path)
        self.rng.bit_generator.state = pickle.loads(d["rng"].tobytes())
        self.x, self.y, self.age, self.life = d["x"], d["y"], d["age"], d["life"]
        self.ppc = None
        self.set_camera(*d["cam"])
        self.canvas = d["canvas"]


# ----------------------------------------------------------------- text ---

def font(size, scale):
    return ImageFont.truetype(MONO, max(int(round(size * scale)), 6))


def text(draw, xy, s, fnt, alpha, anchor="la", color=WHITE):
    if alpha > 0 and s:
        draw.text(xy, s, font=fnt, fill=color + (int(255 * alpha),), anchor=anchor)


def wrap(s, width=110):
    lines, cur = [], ""
    for word in s.split():
        if len(cur) + len(word) + 1 > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return lines + [cur] if cur else lines


def date_string(t):
    date = np.datetime64("2026-01-01T00:00") + np.timedelta64(int(round(t * 60)), "m")
    return f"{date.item():%d %b %Y  %H:%M}".upper()


def caption_alpha(f, f0, f1):
    return float(np.clip((f - f0) / LABEL_FADE, 0, 1) * np.clip((f1 - LABEL_FADE - f) / LABEL_FADE, 0, 1))


def draw_caption(draw, key, alpha, numbers, frame_w, frame_h, scale):
    label, body = CAPTIONS[key]
    lines = wrap(body.format(**numbers)) if body else []
    y = frame_h - (0.12 + 0.025 * len(lines)) * frame_h / 1.0 * (1080 / frame_h) * scale / scale  # label baseline
    y = frame_h * (0.88 + 0.0 ) + 0 * y
    text(draw, (frame_w / 2, frame_h * 0.875), label, font(22, scale), alpha, "mm")
    for k, line in enumerate(lines):
        text(draw, (frame_w / 2, frame_h * (0.905 + 0.025 * k)), line, font(18, scale), alpha, "mm", (220, 220, 220))


def draw_date_bar(draw, t, frame_w, frame_h, scale, label=None, progress=None):
    x = 0.03 * frame_w
    text(draw, (x, frame_h * 0.955), label or date_string(t), font(16, scale), 1, "lm", (208, 208, 208))
    bar = (x, frame_h * 0.975, x + 0.12 * frame_w, frame_h * 0.975 + 3 * scale)
    p = (t / (N_HOURS - 1)) if progress is None else progress
    draw.rectangle(bar, fill=(40, 50, 64))
    draw.rectangle((bar[0], bar[1], bar[0] + (bar[2] - bar[0]) * np.clip(p, 0, 1), bar[3]), fill=(207, 227, 255))


def draw_key(frame, draw, frame_w, frame_h, scale):
    key = Image.fromarray((TEMP_CMAP(np.linspace(0, 1, 256))[None, :, :3] * 255).astype(np.uint8))
    kw, kh = int(0.10 * frame_w), int(6 * scale)
    x1 = 0.97 * frame_w - 40 * scale
    frame.paste(key.resize((kw, kh)), (int(x1 - kw), int(frame_h * 0.945)))
    text(draw, (x1 - kw - 6 * scale, frame_h * 0.948), f"{TEMP_RANGE[0]:g} °C", font(14, scale), 1, "rm", (200, 200, 200))
    text(draw, (x1 + 6 * scale, frame_h * 0.948), f"{TEMP_RANGE[1]:g} °C", font(14, scale), 1, "lm", (200, 200, 200))
    text(draw, (0.97 * frame_w, frame_h * 0.975), "colour = sea surface temperature   brightness = speed", font(14, scale), 1,
         "rm", (200, 200, 200))


def overlay(frame, f, tl, row, world, numbers, scale, section_date=None):
    """All text of a world frame: date and progress (bottom-left), caption (bottom-centre), key, labels, the section line."""
    draw = ImageDraw.Draw(frame)
    fw, fh = frame.size
    if section_date:
        draw_date_bar(draw, 0, fw, fh, scale, label=section_date[0], progress=section_date[1])
    else:
        draw_date_bar(draw, tl["T"][f], fw, fh, scale)
    for f0, f1, key in tl["caps"]:
        if f0 <= f < f1:
            draw_caption(draw, key, caption_alpha(f, f0, f1), numbers, fw, fh, scale)
    if row.get("key"):
        draw_key(frame, draw, fw, fh, scale)
    if row.get("labels") and world is not None:
        for name, (lon, lat, side) in PLACES.items():
            if name not in tl["label_entry"]:
                continue
            sx, sy = world.to_px(lon, lat)
            if not (0 <= sx < fw and 0 <= sy < 0.84 * fh):
                continue
            a = float(np.clip((f - tl["label_entry"][name]) / LABEL_FADE, 0, 1))
            r = 2.5 * scale
            draw.ellipse((sx - r, sy - r, sx + r, sy + r), fill=WHITE + (int(255 * a),))
            dx = 7 * scale if side == "right" else -7 * scale
            text(draw, (sx + dx, sy), name, font(13, scale), a, "lm" if side == "right" else "rm", (225, 225, 225))
    if row.get("section_line") and world is not None:
        r = tl["ROW"][f]
        n = tl["starts"][r + 1] - tl["starts"][r]
        p = np.clip((f - tl["starts"][r] - (n - 2 * FPS)) / (2 * FPS), 0, 1)
        if p > 0:
            (x0, y0), (x1, y1) = world.to_px(SEC_LON[0], SEC_LAT), world.to_px(SEC_LON[1], SEC_LAT)
            draw.line((x0, y0, x0 + (x1 - x0) * p, y0 + (y1 - y0) * p), fill=WHITE, width=max(int(scale * 2), 1))
    return frame


# ---------------------------------------------------- the cross-section ---

def section_data():
    """Daily zonal and vertical velocity and temperature on a regular (depth, x) grid of the section, days 10-16."""
    avg = xr.open_dataset(AVG)
    j = int(np.argmin(np.abs(LAT1D - SEC_LAT)))
    i0, i1 = (int(np.argmin(np.abs(LON1D - lo))) for lo in SEC_LON)
    cols = slice(i0, i1 + 1)
    hs = HDEP[j, cols]
    zr = z_levels(hs, avg.s_rho.values[:, None], avg.Cs_r.values[:, None], float(avg.hc))       # (50, n)
    zgrid = np.arange(0, SEC_DEPTH + 1, 2.0)
    land = ~OCEAN[j, cols]
    x_km = (LON1D[cols] - SEC_LON[0]) * 111.32 * np.cos(np.radians(SEC_LAT))
    days = range(SEC_DAYS[0], SEC_DAYS[1] + 1)
    out = {k: np.zeros((len(days), zgrid.size, hs.size)) for k in ("u", "w", "t")}
    for d, day in enumerate(days):
        sel = avg.isel(ocean_time=day)
        u = u_to_rho(np.nan_to_num(sel.u.isel(eta_u=j).values))[:, cols]
        v = np.nan_to_num(sel.v.isel(eta_v=[j - 1, j]).mean("eta_v").values)[:, cols]
        ue = u * np.cos(ANGLE[j, cols]) - v * np.sin(ANGLE[j, cols])
        ww = np.nan_to_num(sel.w.isel(eta_rho=j, xi_rho=cols).values)
        w = 0.5 * (ww[1:] + ww[:-1])
        t = sel.temp.isel(eta_rho=j, xi_rho=cols).values
        for c in range(hs.size):
            dep = -zr[:, c]                                           # decreasing with level index
            for k, arr in (("u", ue), ("w", w), ("t", t)):
                out[k][d, :, c] = np.interp(zgrid, dep[::-1], arr[::-1, c], left=arr[-1, c], right=np.nan)
    for k in out:
        out[k][:, :, land] = np.nan
    return dict(x_km=x_km, zgrid=zgrid, depth=np.where(land, 0, hs), land=land, **out)


def section_frames(n, scale, rng, stride=1):
    """Yields (image uint8, (date label, progress)) of the cross-section rendered with the particle method."""
    D = section_data()
    fw, fh = int(round(W * scale)), int(round(H * scale))
    kx, kz = SEC_PX_PER_KM * scale, SEC_PX_PER_M * scale               # px per km, px per m
    top = SEC_TOP * scale
    nout = int(np.ceil(n / stride))
    dt_s = (SEC_DAYS[1] - SEC_DAYS[0]) * 86400 / nout                  # seconds of model time per output frame
    xmax = D["x_km"][~D["land"]].max()
    canvas = np.zeros((fh, fw, 3))
    depth_px = np.interp(np.arange(fw) / kx, D["x_km"], D["depth"]) * kz + top
    coast_px = xmax * kx
    water = np.zeros((fh, fw), bool)
    for c in range(fw):
        if c < coast_px:
            water[int(top):int(min(depth_px[c], fh)), c] = True
    wet_r, wet_c = np.nonzero(water)
    m = int(DENSITY * wet_r.size)
    idx = rng.integers(wet_r.size, size=m)
    x, y = wet_c[idx] + rng.random(m), wet_r[idx] + rng.random(m)
    age, life = rng.integers(0, LIFE[1], m), rng.integers(LIFE[0], LIFE[1], m)
    bottom_poly = [(c, depth_px[c]) for c in range(int(coast_px))] + [(coast_px, fh), (0, fh)]

    def field(frac):
        d = frac * (SEC_DAYS[1] - SEC_DAYS[0])
        k, f = min(int(d), len(D["u"]) - 2), d - min(int(d), len(D["u"]) - 2)
        return tuple((1 - f) * D[q][k] + f * D[q][k + 1] for q in ("u", "w", "t"))

    def at(a, x, y):                                                  # field (zgrid, x_km) sampled at pixels
        return map_coordinates(np.nan_to_num(a), [(y - top) / kz / 2.0, np.interp(x / kx, D["x_km"], np.arange(D["x_km"].size))],
                               order=1, mode="nearest")

    decay = 0.94
    for out in range(-WARMUP[0], nout):
        frac = max(out, 0) / max(nout - 1, 1)
        u, w, t = field(frac)
        canvas *= decay
        vx, vy = at(u, x, y) * dt_s * GAIN * kx / 1000, -at(w, x, y) * dt_s * GAIN * kz
        xn, yn = x + vx, y + vy
        ii, jj = np.clip(xn.astype(int), 0, fw - 1), np.clip(yn.astype(int), 0, fh - 1)
        alive = water[jj, ii] & (age < life)
        spd = np.hypot(vx, vy)[alive] / (3.0 * scale)
        fade = np.minimum(age / FADE, (life - age) / FADE).clip(0, 1)[alive]
        amp = np.clip(spd, 0, 1) ** GAMMA * fade
        rgb = sst_rgb(at(t, x[alive], y[alive]))
        splat(canvas, x[alive], y[alive], xn[alive], yn[alive], rgb, amp)
        x, y, age, life = xn[alive], yn[alive], age[alive] + 1, life[alive]
        nd = m - x.size
        idx = rng.integers(wet_r.size, size=nd)
        x, y = np.r_[x, wet_c[idx] + rng.random(nd)], np.r_[y, wet_r[idx] + rng.random(nd)]
        age, life = np.r_[age, np.zeros(nd, int)], np.r_[life, rng.integers(LIFE[0], LIFE[1], nd)]
        if out < 0:
            continue
        trails = 1 - np.exp(-canvas)
        img = trails + 0.15 * np.clip(trails.sum(-1) - 2.4, 0, None)[..., None]
        img[~water] = 0
        frame = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        draw = ImageDraw.Draw(frame)
        draw.polygon(bottom_poly, fill=(38, 38, 38))
        draw.rectangle((coast_px, 0, fw, fh), fill=(38, 38, 38))
        gen = contourpy.contour_generator(D["x_km"] * kx, D["zgrid"] * kz + top, np.ma.masked_invalid(t))
        for level in range(int(TEMP_RANGE[0]), int(TEMP_RANGE[1]) + 1):
            for line in gen.lines(level):
                if len(line) > 1:
                    draw.line([tuple(p) for p in line], fill=(120, 120, 120), width=1)
        draw.line((0, top, coast_px, top), fill=(160, 160, 160), width=1)
        for dep in (0, 100, 200, 300):
            text(draw, (8 * scale, top + dep * kz), f"{dep} m", font(13, scale), 1, "lm", (150, 150, 150))
        day = np.datetime64("2026-01-10") + np.timedelta64(int(frac * 6 * 24 * 60), "m")
        yield np.asarray(frame), (f"{day.item():%d %b %Y  %H:%M}".upper() + "   section 40.8 S", frac)


# ------------------------------------------------- ending and credits ---

def ending_frames(n, scale, rng, field, stride=1):
    """The whole domain in portrait as the flow texture of animate_run_lic.py (its --single blue mode) at hour 744.

    The field is frozen; the ripple phase advances every frame as in that script, so the streaks crawl downstream.
    Yields full-frame uint8 images (the portrait panel centred on black).
    """
    import animate_run_lic as lic_mod
    lic_mod.TEMP_CMAP = lic_mod.SINGLE_HUE_CMAP
    speed, sst, vx, vy, ocean = lic_mod.fields(xr.open_dataset(RUN), G, N_HOURS - 1)
    noise = (np.random.default_rng(0).random(ocean.shape) < lic_mod.NOISE_FRAC).astype(float)
    fw, fh = int(round(W * scale)), int(round(H * scale))
    mw = int(round(NX * fh / NY))
    for k in range(int(np.ceil(n / stride))):
        hours = k * stride * lic_mod.ADVANCE * lic_mod.FPS / FPS                 # the script's crawl speed at 24 fps
        tex = lic_mod.lic(vx, vy, ocean, noise, int(lic_mod.T_HALF / lic_mod.DT), lic_mod.DT, lic_mod.T_HALF,
                          lic_mod.RIPPLE, 2 * np.pi * hours / lic_mod.RIPPLE)
        img = lic_mod.composite(speed, sst, tex, ocean)[::-1]                    # north up
        panel = Image.fromarray((img * 255).astype(np.uint8)).resize((mw, fh), Image.LANCZOS)
        frame = np.zeros((fh, fw, 3), np.uint8)
        frame[:, (fw - mw) // 2:(fw - mw) // 2 + mw] = np.asarray(panel)
        yield frame


def credits_frame(seconds, total, scale):
    fw, fh = int(round(W * scale)), int(round(H * scale))
    frame = Image.new("RGB", (fw, fh), (0, 0, 0))
    draw = ImageDraw.Draw(frame)
    out = float(np.clip((total - seconds), 0, 1))
    for k, group in enumerate(CREDITS):
        a = float(np.clip((seconds - 1 - 2 * k) * 2, 0, 1)) * out
        for i, line in enumerate(group):
            gap = 0.045 if k == 0 else 0.035                          # more room under the big first line
            text(draw, (fw / 2, fh * (0.32 + 0.11 * k + gap * i)), line, font(CREDITS_PT.get((k, i), 18 if i else 22), scale),
                 a, "mm", (200, 200, 200) if i else WHITE)
    return np.asarray(frame)


# ------------------------------------------------------------- rendering ---

def warm_up(world, t, dt, field, fw, strength, scale):
    for _ in range(int(np.clip(3 / (1 - decay_for(dt, world.ppc, scale)), *WARMUP))):
        world.advance(t, dt, field, fw, strength)


def still(r, at=None, hour=None, scale=1.0):
    """One still of row r (at `at` seconds into it, default the middle) -> video/film/v3/previews/NN_name[...].png."""
    feat = features()
    numbers = feat["numbers"]
    suffix = ""
    if isinstance(hour, str):                                         # a cold-open candidate
        k = int(hour[-1])
        hour = max(feat["cold_open_candidates"][k] - 3, 0)
        suffix = f"_h{hour}"
    tl = compile(feat, cold_open_hour=hour)
    row = ROWS[r]
    f0, f1 = tl["starts"][r], tl["starts"][r + 1]
    f = f0 + (int(at * FPS) if at is not None else (f1 - f0) // 2)
    if at is not None:
        suffix += f"_{at:g}s"
    mw, mh = int(round(W * scale)), int(round(H * scale))
    rng = np.random.default_rng(r)
    (V3 / "previews").mkdir(parents=True, exist_ok=True)
    out = V3 / "previews" / f"{r + 1:02d}_{row['name']}{suffix}.png"
    field = Fields()
    if row["kind"] == "credits":
        Image.fromarray(credits_frame((f - f0) / FPS, row["seconds"], scale)).save(out)
    elif row["kind"] == "ending":
        img = next(ending_frames(f1 - f0, scale, rng, field))                     # every LIC frame looks alike
        Image.fromarray(img).save(out)
    elif row["kind"] == "section":
        for k, (img, date) in enumerate(section_frames(f1 - f0, scale, rng)):
            if k == f - f0:
                break
        frame = overlay(Image.fromarray(img).convert("RGBA"), f, tl, row, None, numbers, scale, section_date=date)
        frame.convert("RGB").save(out)
    else:
        world = World(mw, mh, rng, scale, wcorr=corridor_weight(feat["path"]))
        world.set_camera(tl["CX"][f], tl["CY"][f], mw / tl["WD"][f])
        dt = tl["T"][f] - tl["T"][f - 1] if f > 0 else tl["T"][1] - tl["T"][0]
        if dt <= 0:
            dt = FROZEN_DT
        warm_up(world, tl["T"][f] - dt, dt, field, tl["FW"][f], tl["CORR"][f], scale)
        sst = world.advance(tl["T"][f] - dt, dt, field, tl["FW"][f], tl["CORR"][f])
        frame = Image.fromarray(world.view(sst)).convert("RGBA")
        overlay(frame, f, tl, row, world, numbers, scale).convert("RGB").save(out)
    print(f"wrote {out}  (frame {f}, hour {tl['T'][f]:.1f})")
    return out


def storyboard():
    feat = features()
    print(motion_report(compile(feat)))
    with Pool(min(8, len(STORYBOARD))) as pool:
        paths = pool.starmap(still, STORYBOARD)
    cols, tw, th = 4, 480, 270
    rows = int(np.ceil(len(paths) / cols))
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 34) + 10), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)
    for k, p in enumerate(paths):
        X, Y = 10 + (k % cols) * (tw + 10), 10 + (k // cols) * (th + 34)
        sheet.paste(Image.open(p).resize((tw, th), Image.LANCZOS), (X, Y))
        draw.text((X, Y + th + 6), p.stem, font=font(14, 1), fill=WHITE)
    out = V3 / "storyboard.png"
    sheet.save(out)
    print(f"wrote {out}")


def render(mode, start_row=0):
    """The film (render, 4K) or its half-size, every-4th-frame draft; frames go to a folder, then ffmpeg."""
    scale, stride = (0.5, 4) if mode == "draft" else (RENDER_SCALE, 1)
    fps = FPS // stride
    feat = features()
    numbers = feat["numbers"]
    tl = compile(feat)
    N = tl["T"].size
    starts = tl["starts"]
    mw, mh = int(round(W * scale)), int(round(H * scale))
    folder = V3 / f"frames_{mode}"
    folder.mkdir(parents=True, exist_ok=True)
    (V3 / "checkpoints").mkdir(exist_ok=True)
    json.dump([dict(row=r + 1, name=row["name"], start=starts[r], end=starts[r + 1]) for r, row in enumerate(ROWS)],
              open(V3 / "chapters.json", "w"), indent=1)
    field = Fields()
    rng = np.random.default_rng(3)
    world = World(mw, mh, rng, scale, wcorr=corridor_weight(feat["path"]))
    f_start = starts[start_row]
    if start_row > 0:
        world.load(V3 / "checkpoints" / f"{start_row + 1:02d}_{mode}.npz")
    else:
        world.set_camera(tl["CX"][0], tl["CY"][0], mw / tl["WD"][0])
        dt0 = tl["T"][stride] - tl["T"][0]
        warm_up(world, tl["T"][0] - dt0, dt0, field, tl["FW"][0], 0.0, scale)
    section = ending = None
    last_world = np.zeros((mh, mw, 3), np.uint8)
    dis = int(DISSOLVE_S * FPS)
    saver, pending = ThreadPoolExecutor(2), []                        # PNG writes overlap the next frame's work

    def save(image, k):
        pending.append(saver.submit(image.save, folder / f"frame_{k:05d}.png", compress_level=1))
        while len(pending) > 4:
            pending.pop(0).result()
    for f in range(f_start, N, stride):
        r = int(tl["ROW"][f])
        row = ROWS[r]
        if f in starts and f > f_start:
            world.save(V3 / "checkpoints" / f"{r + 1:02d}_{mode}.npz")
        f_row, n_row = f - starts[r], starts[r + 1] - starts[r]
        if row["kind"] in ("ending", "credits"):
            if row["kind"] == "credits":
                img = credits_frame(f_row / FPS, row["seconds"], scale)
            else:
                if ending is None:
                    ending = ending_frames(n_row, scale, rng, field, stride)
                e = next(ending)
                a = np.clip(f_row / dis, 0, 1) * np.clip((n_row - f_row) / dis, 0, 1)
                img = ((1 - np.clip(f_row / dis, 0, 1)) * last_world + a * e).astype(np.uint8)
            save(Image.fromarray(img), f // stride)
            print(f"{mode}: frame {f // stride + 1}/{(N + stride - 1) // stride}", end="\r", flush=True)
            continue
        world.set_camera(tl["CX"][f], tl["CY"][f], mw / tl["WD"][f])
        dt = tl["T"][f] - tl["T"][f - stride] if f >= stride else tl["T"][stride] - tl["T"][0]
        if dt < 0:
            world.rewind()
            sst = field(tl["T"][f])[2]
        else:
            sst = world.advance(tl["T"][f] - dt, dt, field, tl["FW"][f], tl["CORR"][f])
        img = world.view(sst)
        last_world = img
        date = None
        if row["kind"] == "section":
            if section is None:
                section = section_frames(n_row, scale, rng, stride)
            s_img, date = next(section)
            a = np.clip(f_row / dis, 0, 1) * np.clip((n_row - f_row) / dis, 0, 1)
            img = ((1 - a) * img + a * s_img).astype(np.uint8)
            date = date if a > 0.5 else None
        frame = overlay(Image.fromarray(img).convert("RGBA"), f, tl, row, world if date is None else None, numbers, scale,
                        section_date=date)
        save(frame.convert("RGB"), f // stride)
        print(f"{mode}: frame {f // stride + 1}/{(N + stride - 1) // stride}  row {r + 1} {row['name']}", end="\r", flush=True)
    for job in pending:
        job.result()
    saver.shutdown()
    n_out = (N + stride - 1) // stride
    missing = [k for k in range(n_out) if not (folder / f"frame_{k:05d}.png").exists()]
    if missing:
        print(f"\n{len(missing)} frames missing (first {missing[0]}); not encoding")
        return
    out = V3 / "draft.mp4" if mode == "draft" else FINAL
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-framerate", str(fps),
                    "-i", str(folder / "frame_%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                    "-preset", "slow", "-profile:v", "high", "-level", "5.1", "-movflags", "+faststart", str(out)], check=True)
    print(f"\nwrote {out}  ({n_out} frames, {fps} fps, {n_out / fps:.1f} s)")


def main():
    mode = sys.argv[1]
    arg = lambda flag, cast, default=None: cast(sys.argv[sys.argv.index(flag) + 1]) if flag in sys.argv else default
    if mode == "features":
        features()
    elif mode == "timeline":
        print(motion_report(compile(features())))
    elif mode == "preview":
        hour = arg("--hour", str)
        still(int(sys.argv[2]) - 1, at=arg("--at", float), hour=int(hour) if hour and hour.isdigit() else hour,
              scale=arg("--scale", float, 1.0))
    elif mode == "storyboard":
        storyboard()
    elif mode in ("draft", "render"):
        render(mode, start_row=arg("--from", int, 1) - 1)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
