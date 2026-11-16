"""Paths, style and helpers shared by the run figure scripts (misc_scripts/plot_run_*.py).

The figures follow the style of Apps/moana/Figures (180 mm wide, lettered panels, Mercator maps,
land from the model mask, square-root depth axis for sections).

Every script reads one hour of the one-month test run (RUN) and the grid file (GRID), both opened
with xarray; derived fields (grid-aligned u and v, vorticity, divergence, N2) come from xroms.
"""
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
import xroms
from matplotlib import patheffects

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "post-processing figs"
RUN = Path("/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_his.nc")      # hourly history, 2026-01-01 to 02-01
GRID = Path("/projects/f_omg_1/moa/moana/grid/moana_grid_N50.nc")
DATE = "2026-01-15"
HOUR = "12:00"
WHEN = f"{DATE}T{HOUR}"
SECTION_LAT = -40.0        # latitude of the west-east sections, as in the Apps figures
DEPTH_TICKS = (0, 50, 200, 500, 1000, 2000, 4000)

INK = "#0b0b0b"
INK2 = "#52514e"
LAND = "#bdb8ad"
ACCENT = "#eb6834"
HALO = [patheffects.withStroke(linewidth=1.6, foreground="white")]
MM = 1 / 25.4
FIG_W = 180                # mm, figure width of all run figures

mpl.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "Liberation Sans", "DejaVu Sans"],
    "font.size": 7, "axes.labelsize": 7, "axes.titlesize": 7,
    "xtick.labelsize": 6, "ytick.labelsize": 6, "legend.fontsize": 6,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.5,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "figure.facecolor": "white", "axes.facecolor": "white",
    "savefig.dpi": 300, "pdf.fonttype": 42,
})


# ------------------------------------------------------------------ data ---

def load_hour(when=WHEN):
    """One hour of the run as an xroms dataset (dimension ocean_time kept, length 1) and its xgcm grid.

    The history file has u_eastward and v_northward on rho-points; ds.xroms.u / ds.xroms.v
    rotate them back to the grid-aligned u and v on the u- and v-points when a script needs them.
    """
    ds = xr.open_dataset(RUN).sel(ocean_time=[when]).load()
    ds["zeta"] = ds.zeta.fillna(0)                 # land is NaN in the file; xroms needs finite z everywhere
    ds, xgrid = xroms.roms_dataset(ds, Vtransform=2)   # recomputes z_rho, z_w from zeta (float64)
    ds.xroms.u, ds.xroms.v                         # adds the grid-aligned u, v (needed by vort, convergence)
    return ds, xgrid


def load_grid():
    return xr.open_dataset(GRID)


def section_row(ds, lat=SECTION_LAT):
    """Row index j of the rho grid nearest to a latitude (the grid is Mercator: lat depends on j only)."""
    return int(np.argmin(np.abs(ds.lat_rho.values[:, 0] - lat)))


# ------------------------------------------------------------------ maps ---

def merc(lat):
    """Mercator y (in degrees) of a latitude, so the 5 km grid cells plot square."""
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def lon_label(lon):
    lon = (lon + 180) % 360 - 180
    if np.isclose(abs(lon), 180):
        return "180°"
    return f"{abs(lon):g}°{'E' if lon > 0 else 'W'}"


def lat_label(lat):
    return f"{abs(lat):g}°{'S' if lat < 0 else 'N'}"


def set_lon_ticks(ax, lons, labels=True):
    ax.set_xticks(lons)
    ax.set_xticklabels([lon_label(x) for x in lons] if labels else [])


def set_lat_ticks(ax, lats, labels=True):
    ax.set_yticks(merc(np.asarray(lats, float)))
    ax.set_yticklabels([lat_label(y) for y in lats] if labels else [])


def axes_mm(fig, left, bottom, width, height, **kw):
    """Axes placed in millimetres from the figure's lower-left corner."""
    w, h = fig.get_size_inches() / MM
    return fig.add_axes([left / w, bottom / h, width / w, height / h], **kw)


def map_axes(ax, g, lon=None, lat=None, lat_labels=True):
    """Land colour, coastline from the model mask, Mercator frame with degree ticks.

    lon, lat: (min, max) of the frame; default the whole grid.
    """
    lon = lon or (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = lat or (float(g.lat_rho.min()), float(g.lat_rho.max()))
    ax.set_facecolor(LAND)
    ax.contour(g.lon_rho, merc(g.lat_rho), g.mask_rho, levels=[0.5], colors=INK, linewidths=0.3, zorder=3)
    ax.set_xlim(*lon)
    ax.set_ylim(merc(lat[0]), merc(lat[1]))
    ax.set_aspect("equal")
    step = 5 if lon[1] - lon[0] > 12 else 2 if lon[1] - lon[0] > 5 else 1
    set_lon_ticks(ax, np.arange(np.ceil(lon[0] / step) * step, lon[1], step))
    set_lat_ticks(ax, np.arange(np.ceil(lat[0] / step) * step, lat[1], step), labels=lat_labels)


def mesh(ax, g, field, **kw):
    """pcolormesh of a rho-point field on the Mercator frame; land is left to the axes colour."""
    field = np.where(g.mask_rho.values == 1, field, np.nan)
    return ax.pcolormesh(g.lon_rho, merc(g.lat_rho), field, shading="nearest", rasterized=True, **kw)


def vectors(ax, g, u, v, every, scale, key=0.5, key_pos=(0.86, 0.06), key_size=5.5):
    """Arrows of (u east, v north) every `every` cells, with a key of `key` m/s."""
    sl = np.s_[every // 2::every, every // 2::every]
    ocean = g.mask_rho.values[sl] == 1
    q = ax.quiver(g.lon_rho.values[sl][ocean], merc(g.lat_rho.values[sl])[ocean],
                  u[sl][ocean], v[sl][ocean], scale=scale, scale_units="width",
                  width=0.0025, headwidth=3.5, headlength=4, color=INK, zorder=4)
    ax.quiverkey(q, *key_pos, key, f"{key:g} m s$^{{-1}}$", labelpos="E", coordinates="axes",
                 fontproperties={"size": key_size}, labelsep=0.03)
    return q


def map_figure(ncols, left=12, gap=8, bottom=26, top=12, lon=None, lat=None, g=None):
    """A row of `ncols` full-domain map axes on a FIG_W mm wide figure; returns fig, axes, (w, h)."""
    lon = lon or (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = lat or (float(g.lat_rho.min()), float(g.lat_rho.max()))
    w = (FIG_W - left - 4 - (ncols - 1) * gap) / ncols
    h = w * (merc(lat[1]) - merc(lat[0])) / (lon[1] - lon[0])
    fig = plt.figure(figsize=(FIG_W * MM, (bottom + h + top) * MM))
    axs = [axes_mm(fig, left + k * (w + gap), bottom, w, h) for k in range(ncols)]
    return fig, axs, (w, h)


# ------------------------------------------------------------ sections ---

def depth_axis(ax, dmax, ticks=DEPTH_TICKS):
    """Square-root depth axis (0 at the top), as in the Apps section panels."""
    ax.set_yscale("function", functions=(lambda d: np.sqrt(np.clip(d, 0, None)), np.square))
    ax.set_ylim(dmax, 0)
    ax.set_yticks([t for t in ticks if t <= dmax])
    ax.set_ylabel("Depth (m)")


def section_axes(ax, g, lon=None):
    ax.set_facecolor(LAND)
    lon = lon or (float(g.lon_rho.min()), float(g.lon_rho.max()))
    ax.set_xlim(*lon)
    set_lon_ticks(ax, np.arange(np.ceil(lon[0] / 5) * 5, lon[1], 5))
    tidy(ax)


# ---------------------------------------------------------------- misc ---

def tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def colorbar(fig, mappable, rect, label, ticks=None, orientation="horizontal", **kw):
    cax = axes_mm(fig, *rect)
    cb = fig.colorbar(mappable, cax=cax, orientation=orientation, ticks=ticks, **kw)
    cb.set_label(label, fontsize=6)
    cb.ax.tick_params(labelsize=5.5, length=2, width=0.4)
    cb.outline.set_linewidth(0.4)
    return cb


def panel_label(ax, letter, title, x=-0.06, y=1.02):
    ax.text(x, y, letter, transform=ax.transAxes, fontsize=8, fontweight="bold", ha="right", va="bottom")
    ax.text(0.0, y, title, transform=ax.transAxes, fontsize=6.5, ha="left", va="bottom")


def suptitle(fig, text, left=12):
    fig.text(left / FIG_W, 0.985, text, fontsize=7, va="top")


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    out = OUT / name
    fig.savefig(out, metadata={"Title": out.stem})
    plt.close(fig)
    print(f"wrote {out}")
