#!/usr/bin/env python
"""Particle-trail animation of the surface current (the method behind NASA's Perpetual Ocean and mapped.earth).

Usage (moana_python environment):
    python misc_scripts/animate_run_particles.py 360        # one frame (hour 360) -> video/particles_preview_0360.png
    python misc_scripts/animate_run_particles.py 0 48       # hours 0 to 47 (first, stop) -> video/run_currents_particles.mp4
    python misc_scripts/animate_run_particles.py            # all 745 hours

How it works
  Tracer particles are scattered over the ocean (DENSITY per model cell). Every frame each one is carried
  FRAME_HOURS of model time by the surface current (midpoint rule; velocity bilinear in space and linear in time
  between the hourly outputs, exaggerated GAIN times so slow water visibly drifts). The step is drawn as a short
  line on a canvas whose previous content is multiplied by DECAY each frame, so every particle trails a fading
  comet tail. Line colour = SST at the particle (TEMP_CMAP), brightness = speed (SPEED_MAX, GAMMA). A particle
  that reaches land, leaves the domain or outlives its random LIFE is reborn at a random ocean spot, fading in
  and out over FADE frames so nothing pops. The canvas sits on a dim SST fill (BASE); land is black. Title,
  labels and colour key come from animate_run_lic.draw, so the layout matches the LIC movie.
"""
import shutil
import subprocess
import sys
from functools import lru_cache

import imageio_ffmpeg
import numpy as np
import xarray as xr
from numba import njit
from scipy.ndimage import map_coordinates, zoom

from run_figs_common import REPO, RUN, load_grid
from animate_run_lic import CELL_KM, TEMP_CMAP, TEMP_RANGE, ZOOM, draw

OUT = REPO / "video"
FRAMES = OUT / "particle_frames"
MOVIE = OUT / "run_currents_particles3.mp4"

FRAME_HOURS = 0.25        # model time per frame; 745 hours -> 1490 frames, ~62 s at FPS
FPS = 24
GAIN = 4.0               # visual exaggeration of the drift (1 = true speed)
DENSITY = 0.15            # particles per model cell
DECAY = 0.96             # canvas persistence per frame; a trail fades to 5 % in ~50 frames
LIFE = (150, 400)         # particle lifetime in frames, uniform random
FADE = 20                # frames to fade a particle in after birth and out before death
SPEED_MAX = 0.5          # m/s, full brightness
GAMMA = 1.2              # speed -> brightness curve; > 1 darkens slow water, makes the jets pop
BASE = 0.12              # brightness of the SST fill under the trails
WARMUP = 120             # frames run before the first one is written, so trails exist from the start
LUT = TEMP_CMAP(np.linspace(0, 1, 256))[:, :3]


# ------------------------------------------------------------ fields ---

def hourly_loader(ds, ocean):
    """hourly(k) -> surface u, v (m/s, 0 on land) and SST (land filled) of hour k on the model grid, cached."""
    @lru_cache(maxsize=3)
    def hourly(k):
        sel = dict(ocean_time=k, s_rho=-1)
        u = np.where(ocean, np.nan_to_num(ds.u_eastward.isel(**sel).values), 0.0)
        v = np.where(ocean, np.nan_to_num(ds.v_northward.isel(**sel).values), 0.0)
        sst = ds.temp.isel(**sel).values
        sst = np.where(ocean, sst, np.nanmean(sst))
        return u, v, sst
    return hourly


def fields_at(hourly, t, n):
    """u, v, sst at fractional hour t, linear in time between the bracketing hours."""
    k = min(int(np.floor(t)), n - 2)
    f = t - k
    return tuple((1 - f) * a + f * b for a, b in zip(hourly(k), hourly(k + 1)))


def sample(a, x, y):
    """a (model grid) bilinearly interpolated at the cell coordinates (x along columns, y along rows)."""
    return map_coordinates(a, [y, x], order=1, mode="nearest")


def sst_rgb(sst):
    """Colour of each SST value from the temperature colormap."""
    idx = ((np.clip(sst, *TEMP_RANGE) - TEMP_RANGE[0]) / np.ptp(TEMP_RANGE) * 255).astype(int)
    return LUT[idx]


# --------------------------------------------------------- particles ---

def spawn(m, rng, wet_j, wet_i):
    """m random positions (cell coordinates) uniformly over the ocean cells."""
    idx = rng.integers(wet_j.size, size=m)
    return wet_i[idx] + rng.random(m) - 0.5, wet_j[idx] + rng.random(m) - 0.5


def step(x, y, u, v, scale):
    """One midpoint-rule step; scale converts m/s to cells per frame."""
    vx, vy = sample(u, x, y) * scale, sample(v, x, y) * scale
    xm, ym = x + 0.5 * vx, y + 0.5 * vy
    vx, vy = sample(u, xm, ym) * scale, sample(v, xm, ym) * scale
    return x + vx, y + vy


@njit(cache=True)
def splat(canvas, x0, y0, x1, y1, rgb, amp):
    """Add anti-aliased line segments (pixel coordinates) to the canvas; each crossed pixel gains ~amp * rgb."""
    ny, nx = canvas.shape[:2]
    for p in range(x0.size):
        dx, dy = x1[p] - x0[p], y1[p] - y0[p]
        length = np.sqrt(dx * dx + dy * dy)
        ns = int(length / 0.5) + 1                     # samples every <= 0.5 px
        w = amp[p] * length / ns
        if w <= 0:
            continue
        for s in range(ns):
            f = (s + 0.5) / ns
            px, py = x0[p] + f * dx, y0[p] + f * dy
            i, j = int(np.floor(px)), int(np.floor(py))
            fx, fy = px - i, py - j
            for dj in range(2):
                for di in range(2):
                    ii, jj = i + di, j + dj
                    if 0 <= ii < nx and 0 <= jj < ny:
                        ww = w * (fx if di else 1 - fx) * (fy if dj else 1 - fy)
                        for c in range(3):
                            canvas[jj, ii, c] += ww * rgb[p, c]


def composite(canvas, sst, ocean_px):
    trails = 1.0 - np.exp(-canvas)                      # soft saturation: 1 trail ≈ 0.6, 3 trails ≈ 0.95, never > 1
    img = BASE * sst_rgb(zoom(sst, ZOOM, order=1)) + trails
    img += 0.15 * np.clip(trails.sum(-1) - 2.4, 0, None)[..., None]   # only true pile-ups tint white
    img[~ocean_px] = 0
    return np.clip(img, 0, 1)


# -------------------------------------------------------------- main ---

def main():
    g = load_grid()
    ds = xr.open_dataset(RUN)
    n = ds.ocean_time.size
    times = ds.ocean_time.values
    ocean = g.mask_rho.values == 1
    ny, nx = ocean.shape
    hourly = hourly_loader(ds, ocean)
    OUT.mkdir(exist_ok=True)

    if len(sys.argv) == 2:                                            # one frame, for a look
        first, nframes = int(sys.argv[1]), 1
        path_of = lambda f: OUT / f"particles_preview_{first:04d}.png"
    else:
        first, stop = (int(a) for a in sys.argv[1:3]) if len(sys.argv) > 2 else (0, n)
        stop = min(stop, n)
        nframes = int((stop - 1 - first) / FRAME_HOURS) + 1          # hours first .. stop-1
        FRAMES.mkdir(parents=True, exist_ok=True)
        path_of = lambda f: FRAMES / f"frame_{f:05d}.png"

    rng = np.random.default_rng(0)
    wet_j, wet_i = np.nonzero(ocean)
    m = int(DENSITY * wet_j.size)
    x, y = spawn(m, rng, wet_j, wet_i)
    age = rng.integers(0, LIFE[1], m)                                 # staggered, so deaths never sync up
    life = rng.integers(LIFE[0], LIFE[1], m)
    canvas = np.zeros((ny * ZOOM, nx * ZOOM, 3))
    ocean_px = zoom(ocean.astype(np.uint8), ZOOM, order=0).astype(bool)
    scale = 3600 * FRAME_HOURS * GAIN / (CELL_KM * 1000)             # (m/s) -> cells per frame

    for f in range(-WARMUP, nframes):                                 # negative f: warm-up on the first hour
        t = first + max(f, 0) * FRAME_HOURS
        u, v, sst = fields_at(hourly, t, n)

        x1, y1 = step(x, y, u, v, scale)
        ii, jj = np.rint(x1).astype(int), np.rint(y1).astype(int)
        dead = (ii < 0) | (ii >= nx) | (jj < 0) | (jj >= ny)
        dead[~dead] = ~ocean[jj[~dead], ii[~dead]]
        dead |= age >= life

        alive = ~dead
        speed = np.hypot(sample(u, x[alive], y[alive]), sample(v, x[alive], y[alive]))
        fade = np.minimum(age[alive] / FADE, (life[alive] - age[alive]) / FADE).clip(0, 1)
        amp = np.clip(speed / SPEED_MAX, 0, 1) ** GAMMA * fade
        rgb = sst_rgb(sample(sst, x[alive], y[alive]))
        canvas *= DECAY
        splat(canvas, (x[alive] + 0.5) * ZOOM - 0.5, (y[alive] + 0.5) * ZOOM - 0.5,
              (x1[alive] + 0.5) * ZOOM - 0.5, (y1[alive] + 0.5) * ZOOM - 0.5, rgb, amp)

        x, y, age = x1, y1, age + 1
        nd = int(dead.sum())
        x[dead], y[dead] = spawn(nd, rng, wet_j, wet_i)
        age[dead], life[dead] = 0, rng.integers(LIFE[0], LIFE[1], nd)

        if f < 0:
            continue
        k = min(int(np.floor(t)), n - 2)
        when = str(times[k] + (t - k) * (times[k + 1] - times[k]))[:16]
        draw(composite(canvas, sst, ocean_px), g, when, f / max(nframes - 1, 1), path_of(f))
        print(f"frame {f + 1}/{nframes}", end="\r", flush=True)

    if nframes == 1:
        print(f"wrote {path_of(0)}")
        return
    print(f"\nrendered {nframes} frames")
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(FRAMES / "frame_%05d.png"),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=black",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart",
                    str(MOVIE)], check=True)
    shutil.rmtree(FRAMES)
    print(f"wrote {MOVIE}  ({nframes} frames, {FPS} fps, {nframes / FPS:.0f} s)")


if __name__ == "__main__":
    main()