#!/usr/bin/env python
"""Where Two Oceans Meet: a cinematic 16:9 edit of the surface-current run (brief: video/cinematic_breif.md).

Usage (moana_python environment; on Amarel: sbatch scripts/make_film.slurm <the same arguments>):
    python misc_scripts/make_film.py preview 3      # mid-shot still of shot 3 -> video/film/previews/03_eddy_front.png
    python misc_scripts/make_film.py preview all    # one still per shot
    python misc_scripts/make_film.py preview 3 --hours 480 680   # same shot over other model hours (candidate windows)
    python misc_scripts/make_film.py draft 3        # half resolution, every 4th frame -> video/film/draft/03_eddy_front.mp4
    python misc_scripts/make_film.py render 3       # full clip -> video/film/03_eddy_front.mp4 (1920 x 1080, 24 fps)
    python misc_scripts/make_film.py render all
    python misc_scripts/make_film.py join           # clips, 1 s black head and tail -> video/film/nz_currents_film.mp4

Each entry of SHOTS is one scene: a model-hour range, a duration, a region (lon/lat box or "full"), a camera
(locked, push-in or track), a time profile (relative model hours per frame, eased, normalised so the shot
spans its hour range exactly) and its text. A shot may instead hold `parts`, several such scenes rendered as
one continuous take: between them the camera flies from one window to the next in `travel` seconds while the
particles keep flowing (the later parts' hours then only set a span; they start where the flight ends).
Particles, trails and colours are those of animate_run_particle.py (hue = SST, brightness = speed, land black)
with the film defaults below.

Camera. A shot's window is a 16:9 box in model-cell coordinates (centre, width). The grid is Mercator and its
cells are square in index space, so a window is a map. The trail canvas covers the union of the shot's windows
at the resolution of the tightest one (1920 px wide); each frame crops its window out of the canvas. Particles
live on the canvas plus a margin, so they can enter from outside; their number is DENSITY per pixel of ocean.
Full-domain shots are portrait, 918 x 1080 px, centred, with the title and the colour key on the black panels.

Time. A frame that advances more than 1 h of model time is advected in sub-steps of <= 1 h. The canvas decay
of each frame is set from the zoom and the time step so that a 0.5 m/s particle always leaves a trail about
TRAIL_PX long (a fixed decay per frame left the slow wide shots empty: the particles move a tenth of a pixel
per frame there). Particle lifetimes count output frames. A frozen shot (tag) keeps model time fixed and lets
the particles drift FROZEN_DT per frame in that field.
"""
import os
import shutil
import subprocess
import sys

import imageio_ffmpeg
import matplotlib
import numpy as np
import xarray as xr
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates

from run_figs_common import REPO, RUN, load_grid, merc
from animate_run_lic import PLACES, TEMP_CMAP, TEMP_RANGE
from animate_run_particle import fields_at, hourly_loader, sample, splat, spawn, sst_rgb

FILM = REPO / "video" / "film"
W, H = 1920, 1080
FPS = 24
GAIN = 3.0               # visual exaggeration of the drift
DENSITY = 0.005          # particles per pixel of ocean (about half the look of the wide particle movie); a shot may set its own
TRAIL_PX = 130           # trail length in pixels (at 1080p) of a 0.5 m/s particle, at any zoom and time rate (the look Suman approved)
CELL_M = 4800            # typical cell size, only for the trail-length rule (the advection uses pm)
GAMMA = 1.2              # speed -> brightness curve
SPEED_MAX = 0.5          # m/s, full brightness
BASE = 0.12              # dim SST fill under the trails (shot 1 sets it to 0)
LIFE = (150, 400)        # particle lifetime, output frames
FADE = 20                # frames to fade a particle in and out
WARMUP = (120, 2400)     # frames advected before the first one is written: at least, at most (3 trail lifetimes)
FROZEN_DT = 0.25         # hours of drift per frame when model time is frozen
MARGIN = 0.15            # seeding margin around the canvas, as a fraction of the window
LABEL_FADE = 12          # frames
N_HOURS = 745
TITLE, SUBTITLE = "New Zealand", "A Month of Currents"
FILM_TITLE = "Where Two Oceans Meet"
DATA_LINES = ["MOANA MODEL (ROMS), HOURLY SURFACE CURRENT AND SST", "1 JANUARY - 1 FEBRUARY 2026, TEST RUN WITHOUT RIVERS"]
CREDITS = ["MOANA PROJECT  ·  ROMS", "SURFACE CURRENTS AND SST", "1-31 JANUARY 2026 (TEST RUN, NO RIVERS)", "",
           "NIKKI NIKOLOVA & SUMAN SHEKHAR", "RUTGERS UNIVERSITY OCEAN MODELING GROUP"]

# The shot list (brief, "The shot list"). region = (lon0, lon1, lat0, lat1) in degrees E and N, or "full".
# rate = 1, 2 or 3 relative model-hours-per-frame values, eased through the shot. hold = seconds of freeze at the end.
SHOTS = [
    dict(name="cold_open", hours=(8, 38), seconds=20, region=(173.5, 175.5, -41.9, -40.6), camera="locked",
         rate=[1], base=0.0, title_at=12),                                 # flood tide peaks at hour 11
    dict(name="the_wide", hours=(30, 60), seconds=30, region="full", camera="locked", rate=[1],
         labels="staggered", key=True),
    dict(name="eddy_front", travel=4, parts=[                                # one take: East Cape, then a 4 s flight to the rise
        dict(hours=(150, 350), seconds=25, region=(175.5, 181.0, -42.5, -37.0), camera="push 0.75", rate=[0.1, 0.5],
             place=("EAST CAPE", 178.55, -37.69)),
        dict(hours=(0, 150), seconds=25, region=(173.0, 185.0, -45.5, -42.0), camera="track 3", rate=[2, 1],
             place=("CHATHAM RISE", 178.5, -43.4))]),
    dict(name="the_breath", hours=(450, 498), seconds=30, region=(172.5, 176.5, -42.5, -40.0), camera="locked",
         rate=[1]),
    dict(name="the_leak", hours=(500, 650), seconds=20, region=(165.5, 171.0, -48.0, -44.5), camera="push 0.85",
         rate=[1], place=("STEWART ISLAND", 167.9, -47.0)),
    dict(name="the_month", hours=(0, 744), seconds=25, region="full", camera="locked", rate=[0.5, 6, 0.5],
         hold=2, labels="all", key=True, density=0.01),                   # as dense as run_currents_particles3.mp4
    dict(name="tag", hours=(744, 744), seconds=8, region="full", camera="locked", rate=[1],
         labels="all", key=True, reveal=3, credits_at=3.5, density=0.01),  # same density, it follows the month
]
CROSSFADE = {0}          # shots (0-based) that crossfade into the next one, 1 s: cold open -> wide

FONT_DIR = matplotlib.get_data_path() + "/fonts/ttf/"
SERIF_BOLD, SERIF, MONO = FONT_DIR + "DejaVuSerif-Bold.ttf", FONT_DIR + "DejaVuSerif.ttf", FONT_DIR + "DejaVuSansMono.ttf"
INK, INK2, INK3 = (240, 240, 240), (184, 196, 214), (184, 184, 184)


# ----------------------------------------------------------- the grid ---

G = load_grid()
OCEAN = G.mask_rho.values == 1
PM = G.pm.values
NY, NX = OCEAN.shape
LON0, DLON = float(G.lon_rho[0, 0]), float(G.lon_rho[0, 1] - G.lon_rho[0, 0])
MY0, DMY = merc(float(G.lat_rho[0, 0])), merc(float(G.lat_rho[1, 0])) - merc(float(G.lat_rho[0, 0]))


def to_cells(lon, lat):
    """Cell coordinates (x along columns, y along rows; cell centres at integers) of a longitude and latitude."""
    return (lon - LON0) / DLON, (merc(lat) - MY0) / DMY


def smooth(s):
    return s * s * (3 - 2 * s)


def decay_for(dt, ppc, scale):
    """Canvas persistence per frame giving a 0.5 m/s particle a trail of TRAIL_PX pixels."""
    px_per_frame = 0.5 * GAIN * 3600 * dt / CELL_M * ppc
    return float(np.clip(1 - px_per_frame / (TRAIL_PX * scale), 0.3, 0.999))


# ------------------------------------------------------------ the shot ---

def schedule(shot, n):
    """Model hour of each of the n frames: the rate profile, eased, scaled to span the shot's hours."""
    rate = [float(r) for r in shot["rate"]]
    s = np.linspace(0, 1, n)
    if len(rate) == 1:
        p = np.full(n, rate[0])
    elif len(rate) == 2:
        p = rate[0] + (rate[1] - rate[0]) * smooth(s)
    else:
        p = np.where(s < 0.5, rate[0] + (rate[1] - rate[0]) * smooth(np.clip(2 * s, 0, 1)),
                     rate[1] + (rate[2] - rate[1]) * smooth(np.clip(2 * s - 1, 0, 1)))
    c = np.cumsum(p) - p[0]
    h0, h1 = shot["hours"]
    return h0 + (h1 - h0) * c / max(c[-1], 1e-9)


def box_cells(region):
    """(x0, x1, y0, y1) in cell coordinates of a lon/lat box, or of the whole grid."""
    if region == "full":
        return -0.5, NX - 0.5, -0.5, NY - 0.5
    lon0, lon1, lat0, lat1 = region
    x0, y0 = to_cells(lon0, lat0)
    x1, y1 = to_cells(lon1, lat1)
    return x0, x1, y0, y1


def windows(shot, n):
    """Camera of each frame: centre cx, cy and width w (cells); the height is w * 9 / 16, or the whole grid."""
    x0, x1, y0, y1 = box_cells(shot["region"])
    cx, cy = np.full(n, (x0 + x1) / 2), np.full(n, (y0 + y1) / 2)
    if shot["region"] == "full":
        return cx, cy, np.full(n, x1 - x0)
    s = smooth(np.linspace(0, 1, n))
    w = np.full(n, max(x1 - x0, (y1 - y0) * 16 / 9))           # the 16:9 window that contains the box
    kind, *arg = shot["camera"].split()
    if kind == "push":                                           # width shrinks to arg * width
        w = w * (1 - (1 - float(arg[0])) * s)
    elif kind == "track":                                        # centre moves arg degrees east
        d = float(arg[0]) / DLON
        w = np.full(n, (x1 - x0) - d)
        cx = x0 + w / 2 + d * s
    return cx, cy, w


def timeline(shot):
    """Model hour and camera (cx, cy, w) of every frame of a shot.

    A shot with `parts` is several scenes joined by camera flights of `travel` seconds: during a flight the
    camera eases from the end of one part to the start of the next and the time rate eases between the two.
    """
    T, CX, CY, Wc = [], [], [], []
    for part in shot.get("parts", [shot]):
        n = part["seconds"] * FPS
        t, (cx, cy, w) = schedule(part, n), windows(part, n)
        if T:
            m = int(shot["travel"] * FPS)
            s = smooth(np.arange(1, m + 1) / (m + 1))
            rate_before, rate_after = T[-1][-1] - T[-1][-2], t[1] - t[0]
            rate = rate_before + (rate_after - rate_before) * s
            T.append(T[-1][-1] + np.cumsum(rate))
            CX.append(CX[-1][-1] + (cx[0] - CX[-1][-1]) * s)
            CY.append(CY[-1][-1] + (cy[0] - CY[-1][-1]) * s)
            Wc.append(Wc[-1][-1] + (w[0] - Wc[-1][-1]) * s)
            t = t - t[0] + T[-1][-1] + rate[-1]
        T.append(t), CX.append(cx), CY.append(cy), Wc.append(w)
    return [np.concatenate(a) for a in (T, CX, CY, Wc)]


def map_size(full, scale):
    """Pixel size of the map part of the frame: the full 16:9 frame, or a portrait panel for the whole domain."""
    h = int(round(H * scale))
    return (int(round(NX * h / NY)), h) if full else (int(round(W * scale)), h)


# ----------------------------------------------------------- drawing ---

def text(draw, xy, s, font, alpha, color=INK, anchor="la"):
    if alpha > 0:
        draw.text(xy, s, font=font, fill=color + (int(255 * alpha),), anchor=anchor)


def label_alpha(f, start, sx, sy, mw, mh, scale):
    """Fade of a map label: in over LABEL_FADE frames from `start`, and out near the edge of the map."""
    if not (0 <= sx < mw and 0 <= sy < mh):
        return 0.0
    edge = min(sx, mw - sx, sy, mh - sy) / (40 * scale)
    return float(np.clip((f - start) / LABEL_FADE, 0, 1) * np.clip(edge, 0, 1))


def overlay(frame, shot, f, n, t, cam, map_box, scale):
    """Text of frame f: title panels and colour key (full shots), place labels, shot titles, credits."""
    cx, cy, w, h = cam
    mx, my, mw, mh = map_box
    ppc = mw / w
    to_px = lambda lon, lat: ((to_cells(lon, lat)[0] - (cx - w / 2)) * ppc, mh - (to_cells(lon, lat)[1] - (cy - h / 2)) * ppc)
    draw = ImageDraw.Draw(frame)
    F = lambda path, size: ImageFont.truetype(path, int(size * scale))

    if shot.get("labels"):
        for i, (name, (lon, lat, side)) in enumerate(PLACES.items()):
            sx, sy = to_px(lon, lat)
            a = label_alpha(f, i * LABEL_FADE if shot["labels"] == "staggered" else 0, sx, sy, mw, mh, scale)
            if a > 0:
                r = 3 * scale
                draw.ellipse((mx + sx - r, my + sy - r, mx + sx + r, my + sy + r), fill=INK + (int(255 * a),))
                dx = 8 * scale if side == "right" else -8 * scale
                text(draw, (mx + sx + dx, my + sy - 4 * scale), name, F(MONO, 15), a, (230, 230, 230),
                     "lb" if side == "right" else "rb")
    for name, lon, lat in [p["place"] for p in shot.get("parts", [shot]) if "place" in p]:
        sx, sy = to_px(lon, lat)
        text(draw, (mx + sx, my + sy), name, F(MONO, 20), label_alpha(f, 0, sx, sy, mw, mh, scale), (230, 230, 230), "mm")
    if "title_at" in shot:
        a = np.clip((f - shot["title_at"] * FPS) / (2 * LABEL_FADE), 0, 1)
        text(draw, (0.06 * frame.width, 0.78 * frame.height), FILM_TITLE, F(SERIF_BOLD, 84), a)

    if shot.get("key"):                                                 # full-domain shots: the two panels
        x = 0.03 * frame.width
        text(draw, (x, 0.08 * frame.height), TITLE, F(SERIF_BOLD, 60), 1)
        text(draw, (x, 0.16 * frame.height), SUBTITLE, F(SERIF, 32), 1, INK2)
        date = np.datetime64("2026-01-01T00:00") + np.timedelta64(int(round(t * 60)), "m")
        text(draw, (x, 0.24 * frame.height), f"{date.item():%d %b %Y  %H:%M} UTC".upper(), F(MONO, 22), 1, (208, 208, 208))
        bar = (x, 0.285 * frame.height, x + 0.20 * frame.width, 0.285 * frame.height + 8 * scale)
        draw.rectangle(bar, fill=(30, 42, 58), outline=(85, 101, 122))
        draw.rectangle((bar[0], bar[1], bar[0] + (bar[2] - bar[0]) * t / (N_HOURS - 1), bar[3]), fill=(207, 227, 255))

        x = mx + mw + 0.03 * frame.width
        text(draw, (x, 0.70 * frame.height), "WATER TEMPERATURE", F(MONO, 16), 1, INK3)
        key = Image.fromarray((TEMP_CMAP(np.linspace(0, 1, 256))[None, :, :3] * 255).astype(np.uint8))
        key = key.resize((int(0.20 * frame.width), int(10 * scale)))
        frame.paste(key, (int(x), int(0.735 * frame.height)))
        text(draw, (x, 0.765 * frame.height), f"{TEMP_RANGE[0]:g}°C", F(MONO, 15), 1, INK3)
        text(draw, (x + 0.20 * frame.width, 0.765 * frame.height), f"{TEMP_RANGE[1]:g}°C", F(MONO, 15), 1, INK3, "ra")
        text(draw, (x + 0.20 * frame.width, 0.80 * frame.height), "BRIGHTNESS = SPEED", F(MONO, 16), 1, INK3, "ra")
        if "credits_at" in shot:
            a = np.clip((f - shot["credits_at"] * FPS) / (2 * LABEL_FADE), 0, 1)
            for i, line in enumerate(CREDITS):
                text(draw, (x, (0.36 + 0.035 * i) * frame.height), line, F(MONO, 16), a, INK3)
        else:
            for i, line in enumerate(DATA_LINES):
                text(draw, (x, (0.88 + 0.03 * i) * frame.height), line, F(MONO, 14), 1, INK3)


# --------------------------------------------------------- rendering ---

def render_shot(i, shot, mode):
    """Render shot i: a mid-shot PNG (preview), a half-size clip of every 4th frame (draft) or the full clip."""
    scale, stride, fps = (0.5, 4, FPS // 4) if mode == "draft" else (1.0, 1, FPS)
    T, CX, CY, Wc = timeline(shot)
    n = T.size
    full = shot.get("region") == "full"
    Hc = np.full(n, float(NY)) if full else Wc * 9 / 16
    mw, mh = map_size(full, scale)
    frame_w, frame_h = int(round(W * scale)), int(round(H * scale))
    mx, my = (frame_w - mw) // 2, 0
    base = shot.get("base", BASE)

    # canvas: union of the windows at the resolution of the tightest one
    ppc = mw / Wc.min()
    ex0, ey0 = (CX - Wc / 2).min(), (CY - Hc / 2).min()
    cw, ch = int(round(((CX + Wc / 2).max() - ex0) * ppc)), int(round(((CY + Hc / 2).max() - ey0) * ppc))
    qy, qx = np.mgrid[0:ch, 0:cw]
    xc, yc = ex0 + (qx + 0.5) / ppc, ey0 + (qy + 0.5) / ppc                 # cell coordinates of canvas pixels
    ocean_c = map_coordinates(OCEAN.astype(float), [yc.ravel(), xc.ravel()], order=1, mode="constant").reshape(ch, cw) > 0.5
    canvas = np.zeros((ch, cw, 3))

    # particles: seeded on the ocean cells of the canvas plus a margin
    m_x, m_y = MARGIN * Wc.max(), MARGIN * Hc.max()
    sx0, sx1, sy0, sy1 = ex0 - m_x, ex0 + cw / ppc + m_x, ey0 - m_y, ey0 + ch / ppc + m_y
    wet_j, wet_i = np.nonzero(OCEAN)
    inside = (wet_i >= sx0) & (wet_i <= sx1) & (wet_j >= sy0) & (wet_j <= sy1)
    wet_j, wet_i = wet_j[inside], wet_i[inside]
    rng = np.random.default_rng(i)
    m = int(shot.get("density", DENSITY) * wet_j.size * ppc ** 2)
    x, y = spawn(m, rng, wet_j, wet_i)
    age, life = rng.integers(0, LIFE[1], m), rng.integers(LIFE[0], LIFE[1], m)
    ds = xr.open_dataset(RUN)
    hourly = hourly_loader(ds, OCEAN)
    frozen = np.isclose(T[-1], T[0])

    def advance(t0, dt, white):
        """Carry the particles dt model hours from hour t0 (sub-steps <= 1 h), drawing each step on the canvas."""
        nonlocal x, y, age, life, canvas
        canvas *= decay_for(dt, ppc, scale)
        nsub = max(1, int(np.ceil(dt)))
        for s in range(nsub):
            t = t0 if frozen else t0 + s * dt / nsub
            u, v, sst = fields_at(hourly, t, N_HOURS)
            step_scale = sample(PM, x, y) * 3600 * dt / nsub * GAIN           # m/s -> cells per sub-step
            vx, vy = sample(u, x, y) * step_scale, sample(v, x, y) * step_scale
            xm, ym = x + 0.5 * vx, y + 0.5 * vy
            x1 = x + sample(u, xm, ym) * step_scale
            y1 = y + sample(v, xm, ym) * step_scale
            ii, jj = np.clip(np.rint(x1).astype(int), 0, NX - 1), np.clip(np.rint(y1).astype(int), 0, NY - 1)
            dead = ~OCEAN[jj, ii] | (x1 < sx0) | (x1 > sx1) | (y1 < sy0) | (y1 > sy1) | (age >= life)
            alive = ~dead
            speed = np.hypot(sample(u, x[alive], y[alive]), sample(v, x[alive], y[alive]))
            fade = np.minimum(age[alive] / FADE, (life[alive] - age[alive]) / FADE).clip(0, 1)
            amp = np.clip(speed / SPEED_MAX, 0, 1) ** GAMMA * fade
            rgb = (1 - white) * sst_rgb(sample(sst, x[alive], y[alive])) + white
            splat(canvas, (x[alive] - ex0) * ppc - 0.5, (y[alive] - ey0) * ppc - 0.5,
                  (x1[alive] - ex0) * ppc - 0.5, (y1[alive] - ey0) * ppc - 0.5, rgb, amp)
            x, y = x1, y1
            nd = int(dead.sum())
            x[dead], y[dead] = spawn(nd, rng, wet_j, wet_i)
            age[dead], life[dead] = 0, rng.integers(LIFE[0], LIFE[1], nd)
        age = age + 1
        return sst

    def image(f, sst, white):
        """The frame: the window cropped from the canvas, resized to the map, on black, with the text."""
        px0, py0 = int(round((CX[f] - Wc[f] / 2 - ex0) * ppc)), int(round((CY[f] - Hc[f] / 2 - ey0) * ppc))
        px1, py1 = int(round((CX[f] + Wc[f] / 2 - ex0) * ppc)), int(round((CY[f] + Hc[f] / 2 - ey0) * ppc))
        win = np.s_[max(py0, 0):min(py1, ch), max(px0, 0):min(px1, cw)]          # only the window is composited
        trails = 1 - np.exp(-canvas[win])
        img = trails + 0.15 * np.clip(trails.sum(-1) - 2.4, 0, None)[..., None]
        if base > 0:
            fill = sst_rgb(map_coordinates(sst, [yc[win].ravel(), xc[win].ravel()], order=1, mode="nearest"))
            img += base * (1 - white) * fill.reshape(img.shape)
        img[~ocean_c[win]] = 0
        crop = Image.fromarray((np.clip(img, 0, 1)[::-1] * 255).astype(np.uint8))
        if crop.size != (mw, mh):
            crop = crop.resize((mw, mh), Image.LANCZOS)
        frame = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 255))
        frame.paste(crop, (mx, my))
        overlay(frame, shot, f, n, T[f], (CX[f], CY[f], Wc[f], Hc[f]), (mx, my, mw, mh), scale)
        return frame.convert("RGB")

    tag = f"{i + 1:02d}_{shot['name']}" + shot.get("suffix", "")
    frames = list(range(0, n, stride)) if mode != "preview" else list(range(0, n // 2 + 1))
    folder = FILM / f"frames_{tag}_{mode}_{os.getpid()}"                 # own folder: jobs may run side by side
    folder.mkdir(parents=True, exist_ok=True)
    dt0 = (T[min(stride, n - 1)] - T[0]) if not frozen else FROZEN_DT
    for _ in range(int(np.clip(3 / (1 - decay_for(dt0, ppc, scale)), *WARMUP))):
        sst = advance(T[0], dt0, 0.0)
    written = 0
    for k, f in enumerate(frames):
        white = smooth(np.clip(f / (shot["reveal"] * FPS), 0, 1)) if "reveal" in shot else 0.0
        dt = FROZEN_DT if frozen else (T[f] - T[frames[k - 1]] if k > 0 else dt0)
        sst = advance(T[frames[k - 1]] if k > 0 else T[0], dt, white)
        if mode == "preview" and f != frames[-1]:
            continue
        frame = image(f, sst, white)
        if mode == "preview":
            (FILM / "previews").mkdir(exist_ok=True)
            out = FILM / "previews" / f"{tag}.png"
            frame.save(out)
            shutil.rmtree(folder)
            print(f"wrote {out}  (hour {T[f]:.1f}, {m} particles, canvas {cw}x{ch})")
            return
        frame.save(folder / f"frame_{written:05d}.png", compress_level=1)
        written += 1
        print(f"{tag}: frame {written}/{len(frames)}", end="\r", flush=True)
    for _ in range(int(shot.get("hold", 0) * fps)):                      # freeze on the last frame
        frame.save(folder / f"frame_{written:05d}.png", compress_level=1)
        written += 1

    out = (FILM / "draft" if mode == "draft" else FILM) / f"{tag}.mp4"
    out.parent.mkdir(exist_ok=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-framerate", str(fps),
                    "-i", str(folder / "frame_%05d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                    "-movflags", "+faststart", str(out)], check=True)
    shutil.rmtree(folder)
    print(f"\nwrote {out}  ({written} frames, {fps} fps, {written / fps:.1f} s, {m} particles)")


def join():
    """All clips in order with 1 s of black at head and tail; straight cuts, or a 1 s crossfade after CROSSFADE shots."""
    clips = [FILM / f"{i + 1:02d}_{shot['name']}.mp4" for i, shot in enumerate(SHOTS)]
    missing = [c.name for c in clips if not c.exists()]
    if missing:
        sys.exit(f"missing clips: {missing}")
    black = f"color=c=black:s={W}x{H}:r={FPS}:d=1"
    inputs = ["-f", "lavfi", "-i", black] + sum([["-i", str(c)] for c in clips], []) + ["-f", "lavfi", "-i", black]
    durations = [1.0] + [imageio_ffmpeg.count_frames_and_secs(str(c))[1] for c in clips] + [1.0]
    graph = [f"[{k}:v]fps={FPS},format=yuv420p,setsar=1,settb=AVTB[v{k}]" for k in range(len(durations))]   # settb last: fps resets it
    cur, total = "v0", durations[0]
    for k in range(1, len(durations)):
        if (k - 2) in CROSSFADE:                                          # input k-1 is shot k-2
            graph.append(f"[{cur}][v{k}]xfade=transition=fade:duration=1:offset={total - 1:.3f}[c{k}]")
            total += durations[k] - 1
        else:
            graph.append(f"[{cur}][v{k}]concat=n=2:v=1:a=0[c{k}]")
            total += durations[k]
        cur = f"c{k}"
    out = FILM / "nz_currents_film.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", *inputs,
                    "-filter_complex", ";".join(graph), "-map", f"[{cur}]",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", str(out)], check=True)
    print(f"wrote {out}  ({total:.1f} s)")


def main():
    mode = sys.argv[1]
    if mode == "join":
        return join()
    which = range(len(SHOTS)) if sys.argv[2] == "all" else [int(sys.argv[2]) - 1]
    for i in which:
        shot = dict(SHOTS[i])
        if "--hours" in sys.argv:                                         # try the shot over other model hours
            h0, h1 = (int(a) for a in sys.argv[sys.argv.index("--hours") + 1:][:2])
            shot.update(hours=(h0, h1), suffix=f"_h{h0}-{h1}")
        render_shot(i, shot, mode)


if __name__ == "__main__":
    main()
