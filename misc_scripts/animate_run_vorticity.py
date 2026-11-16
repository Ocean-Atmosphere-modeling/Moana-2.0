#!/usr/bin/env python
"""Animation of the surface relative vorticity of the one-month test run, one frame per hour.

Usage (moana_python environment):
    python misc_scripts/animate_run_vorticity.py            # all 745 hours
    python misc_scripts/animate_run_vorticity.py 0 24       # hours 0 to 23 only (first, stop), for a quick look
Writes "post-processing figs/run_vorticity_surface.mp4" (frames at DPI, 12 frames per second).

The frames are rendered in parallel to "post-processing figs/run_vorticity_frames/" and stitched with
the ffmpeg binary that ships with the imageio-ffmpeg package; the frame folder is deleted afterwards.

Vorticity is computed with numpy from the surface u_eastward and v_northward of the history file:
zeta = dv/dx - du/dy on rho-points, with centred differences and dx = 1/pm, dy = 1/pn. The grid angle is
smaller than 0.001 rad, so the eastward and northward components are the grid-aligned ones. The maps show
zeta / f (no unit); f < 0 in the southern hemisphere, so zeta / f > 0 is cyclonic. The colour range is fixed
at +-0.4, the 99th percentile of |zeta / f| over the month (checked on every fourth day).
"""
import shutil
import subprocess
import sys
from multiprocessing import Pool

import cmocean
import imageio_ffmpeg
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import TwoSlopeNorm

from run_figs_common import FIG_W, MM, OUT, RUN, axes_mm, colorbar, load_grid, map_axes, merc, mesh

DPI = 500
FPS = 12
RANGE = 0.4
FRAMES = OUT / "run_vorticity_frames"
MOVIE = OUT / "run_vorticity_surface.mp4"


def surface_vorticity(ds, g, k):
    """zeta / f on rho-points at hour k, from the surface eastward and northward velocities."""
    u = np.where(g.mask_rho.values == 1, ds.u_eastward.isel(ocean_time=k, s_rho=-1).values, np.nan)
    v = np.where(g.mask_rho.values == 1, ds.v_northward.isel(ocean_time=k, s_rho=-1).values, np.nan)
    pm, pn = g.pm.values, g.pn.values
    zeta = np.full_like(u, np.nan)
    zeta[1:-1, 1:-1] = ((v[1:-1, 2:] - v[1:-1, :-2]) * pm[1:-1, 1:-1] / 2       # dv/dx
                        - (u[2:, 1:-1] - u[:-2, 1:-1]) * pn[1:-1, 1:-1] / 2)    # du/dy
    return zeta / g.f.values


def frame(k):
    """Render hour k to FRAMES/frame_<k>.png."""
    g = load_grid()
    ds = xr.open_dataset(RUN)
    ro = surface_vorticity(ds, g, k)
    when = str(ds.ocean_time.values[k])[:16].replace("T", " ")

    lon = (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = (float(g.lat_rho.min()), float(g.lat_rho.max()))
    left, bottom, top = 12, 22, 10
    w = 110
    h = w * (merc(lat[1]) - merc(lat[0])) / (lon[1] - lon[0])
    fig = plt.figure(figsize=((left + w + 4) * MM, (bottom + h + top) * MM))
    ax = axes_mm(fig, left, bottom, w, h)
    pm = mesh(ax, g, ro, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -RANGE, RANGE))
    map_axes(ax, g)
    ax.set_title(f"Surface ζ / f,  {when} UTC", loc="left", fontsize=7)
    colorbar(fig, pm, (left, bottom - 12, w, 1.8), "ζ / f   (> 0 cyclonic in the southern hemisphere)",
             ticks=np.linspace(-RANGE, RANGE, 5), extend="both")
    fig.text(left / (left + w + 4), 0.985, "Moana test run (Nikki_run, no rivers), hourly history file",
             fontsize=7, va="top")
    fig.savefig(FRAMES / f"frame_{k:04d}.png", dpi=DPI)
    plt.close(fig)
    return k


def main():
    n = xr.open_dataset(RUN).ocean_time.size
    first, stop = (int(a) for a in sys.argv[1:3]) if len(sys.argv) > 2 else (0, n)
    hours = range(first, min(stop, n))

    FRAMES.mkdir(parents=True, exist_ok=True)
    with Pool(16) as pool:
        for k in pool.imap_unordered(frame, hours):
            print(f"frame {k}", end="\r", flush=True)
    print(f"\nrendered {len(hours)} frames at {DPI} dpi")

    # h264 needs even frame sizes; the pad filter adds one pixel where needed
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-start_number", str(first), "-i", str(FRAMES / "frame_%04d.png"),
                    "-frames:v", str(len(hours)),
                    "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=white",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart",
                    str(MOVIE)], check=True)
    shutil.rmtree(FRAMES)
    print(f"wrote {MOVIE}  ({len(hours)} frames, {FPS} fps, {len(hours) / FPS:.0f} s)")


if __name__ == "__main__":
    main()
