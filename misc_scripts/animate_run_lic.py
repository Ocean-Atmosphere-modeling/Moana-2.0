#!/usr/bin/env python
"""Flow-texture animation of the surface current, in the style of the mapped.earth "week of currents" maps.

Usage (moana_python environment):
    python misc_scripts/animate_run_lic.py 360          # one frame (hour 360) -> video/lic_preview_0360.png
    python misc_scripts/animate_run_lic.py 360 --single # same, temperature on a single-hue (blue) scale
    python misc_scripts/animate_run_lic.py 0 48         # hours 0 to 47 (first, stop) -> video/run_currents_lic.mp4
    python misc_scripts/animate_run_lic.py              # all 745 hours

How a frame is made
  1. Surface u_eastward, v_northward and temp of one hour are upsampled ZOOM times (bilinear) so that one
     model cell (5 km) becomes ZOOM x ZOOM pixels. The grid is Mercator, so the pixel image is a Mercator map.
  2. Line integral convolution (LIC): from every ocean pixel a path is traced forwards and backwards along the
     current for T_HALF "hours" and sparse noise (NOISE_FRAC of pixels) is averaged along it, giving distinct
     fibres. Tracing speed is floored at TRACE_MIN so slow water still forms streaks. A cosine ripple along the
     path, whose phase advances every frame, makes the streaks crawl downstream in the movie.
  3. Colour: hue = sea surface temperature (TEMP_RANGE), brightness = BASE + current speed (SPEED_MAX, GAMMA),
     modulated by the streak texture. Land and background are black.
The frame rate is FPS and the frames are stitched with the ffmpeg binary of the imageio-ffmpeg package.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import cmocean
import imageio_ffmpeg
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
from numba import njit, prange
from scipy.ndimage import zoom

from run_figs_common import REPO, RUN, load_grid, merc

OUT = REPO / "video"
FRAMES = OUT / "lic_frames"
MOVIE = OUT / "run_currents_lic_iter2.mp4"                 # gets a _single suffix with --single

ZOOM = 4                 # pixels per model cell
CELL_KM = 5.0
T_HALF = 40.0            # streak half-length, in hours of advection at the local speed
RIPPLE = 16.0            # period of the ripple along the streak (hours); sets the streak spacing
ADVANCE = 2.0            # hours the texture advances per frame (1 = true speed)
DT = 0.1                 # integration step (hours); 1.5 m/s moves 0.43 px per step
TRACE_MIN = 0.15         # m/s; slower water is traced (not drawn) at this speed, so every streak has some length
NOISE_FRAC = 0.06        # fraction of pixels that seed a streak; lower = sparser, more distinct fibres
TEMP_RANGE = (10.0, 24.0)      # degC, hue
SPEED_MAX = 0.7                # m/s, full brightness
BASE = 0.12                    # brightness of slack water (dim fill so dimmed water is not black)
GAMMA = 1.6                    # speed -> brightness curve; > 1 darkens slow water, makes the jets pop
FPS = 12
DPI = 100

TEMP_CMAP = LinearSegmentedColormap.from_list(          # rainbow: hue = temperature, as in the reference maps
    "water", ["#2846c8", "#36a8e6", "#45d07a", "#f2e24d", "#f2912e", "#e9452b"])
SINGLE_HUE_CMAP = LinearSegmentedColormap.from_list(    # --single: one hue, deep blue (cold) to pale blue (warm)
    "ice", cmocean.cm.ice(np.linspace(0.3, 1.0, 256)))

PLACES = {                     # name: (lon E, lat N, side of the dot for the label)
    "AUCKLAND": (174.76, -36.85, "right"), "HAMILTON": (175.28, -37.79, "left"), "TAURANGA": (176.17, -37.69, "right"),
    "GISBORNE": (178.02, -38.66, "right"), "NAPIER": (176.91, -39.49, "right"), "NEW PLYMOUTH": (174.07, -39.06, "left"),
    "WELLINGTON": (174.78, -41.29, "right"), "NELSON": (173.28, -41.27, "left"), "KAIKOURA": (173.68, -42.40, "right"),
    "CHRISTCHURCH": (172.64, -43.53, "right"), "GREYMOUTH": (171.21, -42.45, "left"), "TIMARU": (171.25, -44.40, "right"),
    "DUNEDIN": (170.50, -45.87, "right"), "INVERCARGILL": (168.35, -46.41, "left"), "WHANGAREI": (174.32, -35.73, "right"),
    "CHATHAM ISLANDS": (183.47, -43.95, "left"),
}


# ------------------------------------------------------------------ LIC ---

@njit(inline="always", cache=True)
def bilinear(a, x, y):
    """a sampled at the fractional pixel position (x, y); x along columns, y along rows."""
    ny, nx = a.shape
    i = min(max(int(np.floor(x)), 0), nx - 2)
    j = min(max(int(np.floor(y)), 0), ny - 2)
    fx, fy = x - i, y - j
    return ((1 - fx) * (1 - fy) * a[j, i] + fx * (1 - fy) * a[j, i + 1]
            + (1 - fx) * fy * a[j + 1, i] + fx * fy * a[j + 1, i + 1])


@njit(parallel=True, fastmath=True, cache=True)
def lic(vx, vy, ocean, noise, nsteps, dt, t_half, ripple, phase):
    """Noise averaged along the current through every ocean pixel, with a Hann envelope and a moving ripple.

    vx, vy in pixels per hour; dt, t_half, ripple in hours; phase in radians.
    """
    ny, nx = noise.shape
    out = np.zeros((ny, nx))
    for j in prange(ny):
        for i in range(nx):
            if not ocean[j, i]:
                continue
            num = 0.0
            den = 0.0
            for direction in (-1.0, 1.0):
                x, y = float(i), float(j)
                for n in range(nsteps):
                    t = direction * n * dt
                    ii, jj = int(round(x)), int(round(y))
                    if ii < 0 or ii >= nx or jj < 0 or jj >= ny or not ocean[jj, ii]:
                        break
                    w = (0.5 + 0.5 * np.cos(np.pi * t / t_half)) * (1.0 + 0.8 * np.cos(2 * np.pi * t / ripple - phase))
                    num += w * noise[jj, ii]
                    den += w
                    x += direction * dt * bilinear(vx, x, y)
                    y += direction * dt * bilinear(vy, x, y)
            out[j, i] = num / den if den > 0 else noise[j, i]
    return out


# --------------------------------------------------------------- frames ---

def fields(ds, g, k):
    """Upsampled surface speed, SST, pixel velocities and ocean mask at hour k."""
    ocean = g.mask_rho.values == 1
    u = np.where(ocean, ds.u_eastward.isel(ocean_time=k, s_rho=-1).values, 0.0)
    v = np.where(ocean, ds.v_northward.isel(ocean_time=k, s_rho=-1).values, 0.0)
    sst = ds.temp.isel(ocean_time=k, s_rho=-1).values
    sst = np.where(ocean, sst, np.nanmean(sst))
    up = lambda a: zoom(np.nan_to_num(a), ZOOM, order=1)
    px_per_m = ZOOM / (CELL_KM * 1000)
    vx, vy = up(u) * 3600 * px_per_m, up(v) * 3600 * px_per_m      # pixels per hour
    s = np.hypot(vx, vy)                                             # floor the tracing speed at TRACE_MIN
    f = np.maximum(1.0, TRACE_MIN * 3600 * px_per_m / np.maximum(s, 1e-9))
    vx, vy = vx * f, vy * f
    ocean_px = zoom(ocean.astype(np.uint8), ZOOM, order=0).astype(bool)
    return up(np.hypot(u, v)), up(sst), vx, vy, ocean_px


def composite(speed, sst, tex, ocean):
    """RGB image: hue from SST, brightness from speed, streaks from the LIC texture."""
    z = (tex - tex[ocean].mean()) / tex[ocean].std()                  # texture as standard score
    streak = np.clip(0.3 + 0.7 * z, 0.0, 2.0)
    bright = np.clip(speed / SPEED_MAX, 0, 1) ** GAMMA
    rgb = TEMP_CMAP((np.clip(sst, *TEMP_RANGE) - TEMP_RANGE[0]) / np.ptp(TEMP_RANGE))[..., :3]
    img = rgb * (BASE + 0.9 * bright * streak)[..., None]
    img += 0.45 * (bright * np.clip(z - 1.0, 0, None))[..., None]  # the brightest streaks go white
    img[~ocean] = 0
    return np.clip(img, 0, 1)


def frame(ds, g, noise, k, path):
    speed, sst, vx, vy, ocean = fields(ds, g, k)
    phase = 2 * np.pi * ADVANCE * k / RIPPLE
    tex = lic(vx, vy, ocean, noise, int(T_HALF / DT), DT, T_HALF, RIPPLE, phase)
    img = composite(speed, sst, tex, ocean)
    draw(img, g, str(ds.ocean_time.values[k])[:16], k / (ds.ocean_time.size - 1), path)


def draw(img, g, when, progress, path):
    """The frame: image with a black band above (title, date) and below (colour key, credits)."""
    ny, nx = img.shape[:2]
    top, bottom = 300, 230                                           # pixels
    fig = plt.figure(figsize=(nx / DPI, (ny + top + bottom) / DPI), facecolor="black")
    ax = fig.add_axes([0, bottom / (ny + top + bottom), 1, ny / (ny + top + bottom)])
    lon = (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = (float(g.lat_rho.min()), float(g.lat_rho.max()))
    ax.imshow(img, origin="lower", extent=(lon[0], lon[1], merc(lat[0]), merc(lat[1])), aspect="auto",
              interpolation="none")
    ax.set_axis_off()
    for name, (plon, plat, side) in PLACES.items():
        ax.plot(plon, merc(plat), "o", ms=4, color="white", mec="black", mew=0.4)
        dx = 0.15 if side == "right" else -0.15
        ax.text(plon + dx, merc(plat) + 0.12, name, color="#e6e6e6", fontsize=11, family="monospace",
                ha="left" if side == "right" else "right", va="bottom")

    y0 = (ny + bottom) / (ny + top + bottom)                         # bottom of the top band
    band = top / (ny + top + bottom)
    fig.text(0.04, y0 + 0.62 * band, "New Zealand", color="#f0f0f0", fontsize=40, family="serif",
             fontweight="bold", va="center")
    fig.text(0.04, y0 + 0.38 * band, "A Month of Currents", color="#b8c4d6", fontsize=24, family="serif", va="center")
    date = np.datetime64(when)
    fig.text(0.04, y0 + 0.16 * band, f"{date.astype('datetime64[D]').item():%d %b %Y}  {when[11:]} UTC".upper(),
             color="#d0d0d0", fontsize=16, family="monospace", va="center")
    fig.patches.append(Rectangle((0.04, y0 + 0.03 * band), 0.36, 0.035 * band, transform=fig.transFigure,
                                 facecolor="#1e2a3a", edgecolor="#55657a", linewidth=0.8))
    fig.patches.append(Rectangle((0.04, y0 + 0.03 * band), 0.36 * progress, 0.035 * band,
                                 transform=fig.transFigure, facecolor="#cfe3ff", edgecolor="none"))

    b = bottom / (ny + top + bottom)
    cax = fig.add_axes([0.58, 0.52 * b, 0.36, 0.06 * b])
    cax.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap=TEMP_CMAP)
    cax.set_axis_off()
    fig.text(0.58, 0.70 * b, "WATER TEMPERATURE", color="#b8b8b8", fontsize=13, family="monospace", va="center")
    fig.text(0.58, 0.38 * b, f"{TEMP_RANGE[0]:g}°C", color="#b8b8b8", fontsize=12, family="monospace", va="center")
    fig.text(0.94, 0.38 * b, f"{TEMP_RANGE[1]:g}°C", color="#b8b8b8", fontsize=12, family="monospace",
             va="center", ha="right")
    fig.text(0.94, 0.18 * b, "BRIGHTNESS = SPEED", color="#b8b8b8", fontsize=13, family="monospace",
             va="center", ha="right")
    fig.text(0.04, 0.62 * b, "MOANA MODEL (ROMS), HOURLY SURFACE CURRENT AND SST", color="#b8b8b8", fontsize=13,
             family="monospace", va="center")
    fig.text(0.04, 0.38 * b, "1 JANUARY - 1 FEBRUARY 2026, TEST RUN WITHOUT RIVERS", color="#b8b8b8",
             fontsize=13, family="monospace", va="center")
    fig.savefig(path, dpi=DPI, facecolor="black")
    plt.close(fig)


# ----------------------------------------------------------------- main ---

def main():
    global TEMP_CMAP
    if "--single" in sys.argv:
        sys.argv.remove("--single")
        TEMP_CMAP = SINGLE_HUE_CMAP
    tag = "_single" if TEMP_CMAP is SINGLE_HUE_CMAP else ""
    g = load_grid()
    ds = xr.open_dataset(RUN)
    n = ds.ocean_time.size
    shape = (g.mask_rho.shape[0] * ZOOM, g.mask_rho.shape[1] * ZOOM)
    noise = (np.random.default_rng(0).random(shape) < NOISE_FRAC).astype(float)   # sparse seeds -> fibres
    OUT.mkdir(exist_ok=True)

    if len(sys.argv) == 2:                                            # one frame, for a look
        k = int(sys.argv[1])
        path = OUT / f"lic_preview_{k:04d}{tag}.png"
        frame(ds, g, noise, k, path)
        print(f"wrote {path}")
        return

    first, stop = (int(a) for a in sys.argv[1:3]) if len(sys.argv) > 2 else (0, n)
    hours = range(first, min(stop, n))
    FRAMES.mkdir(parents=True, exist_ok=True)
    for k in hours:
        frame(ds, g, noise, k, FRAMES / f"frame_{k:04d}.png")
        print(f"frame {k}", end="\r", flush=True)
    print(f"\nrendered {len(hours)} frames")

    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-start_number", str(first), "-i", str(FRAMES / "frame_%04d.png"),
                    "-frames:v", str(len(hours)),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=black",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart",
                    str(MOVIE.with_stem(MOVIE.stem + tag))], check=True)
    shutil.rmtree(FRAMES)
    print(f"wrote {MOVIE}  ({len(hours)} frames, {FPS} fps, {len(hours) / FPS:.0f} s)")


if __name__ == "__main__":
    main()