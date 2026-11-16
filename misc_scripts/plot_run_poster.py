#!/usr/bin/env python
"""Poster versions of the run figures: one standalone panel per quantity, large type.

Usage (moana_python environment):   python misc_scripts/plot_run_poster.py
Writes "post-processing figs/poster/poster_<name>_2026-01-15.png" and ".pdf" for
  sst, sss, currents, vorticity, temp_section, n2_section, submesoscale, tides.

Same data and computations as the plot_run_*.py scripts (one hour of the history file, xroms for
u, v, vorticity, divergence and N2); only the layout differs: no panel letters, one title, 11 pt text.
"""
import cmocean
import matplotlib as mpl
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize, TwoSlopeNorm

from run_figs_common import (ACCENT, DATE, HALO, HOUR, INK, INK2, MM, OUT, RUN, SECTION_LAT, axes_mm, depth_axis,
                             lat_label, load_grid, load_hour, map_axes, merc, mesh, section_axes, section_row, tidy,
                             vectors)

POSTER = OUT / "poster"
W = 150                       # mm, width of every poster panel
mpl.rcParams.update({"font.size": 11, "axes.labelsize": 11, "axes.titlesize": 13, "axes.titleweight": "bold",
                     "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.fontsize": 10,
                     "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8})

g = load_grid()
ds, xgrid = load_hour()
ocean = g.mask_rho.values == 1
j = section_row(ds, SECTION_LAT)


def save(fig, name):
    POSTER.mkdir(exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(POSTER / f"poster_{name}_{DATE}.{ext}", metadata={"Title": f"poster_{name}_{DATE}"})
    plt.close(fig)
    print(f"wrote {POSTER / f'poster_{name}_{DATE}'}.png / .pdf")


def map_figure(title, lon=None, lat=None):
    """A figure with one map axes W mm wide and room for a horizontal colorbar below; returns fig, ax, (w, h)."""
    lon = lon or (float(g.lon_rho.min()), float(g.lon_rho.max()))
    lat = lat or (float(g.lat_rho.min()), float(g.lat_rho.max()))
    w = W - 22
    h = w * (merc(lat[1]) - merc(lat[0])) / (lon[1] - lon[0])
    fig = plt.figure(figsize=(W * MM, (h + 44) * MM))
    ax = axes_mm(fig, 18, 32, w, h)
    ax.set_title(title, loc="left", pad=8)
    return fig, ax, (w, h)


def colorbar(fig, pm, w, label, **kw):
    cax = axes_mm(fig, 18, 32 - 14, w, 3)
    cb = fig.colorbar(pm, cax=cax, orientation="horizontal", **kw)
    cb.set_label(label)
    cb.ax.tick_params(length=3, width=0.6)
    cb.outline.set_linewidth(0.6)


def section_figure(title, h_mm=70):
    fig = plt.figure(figsize=(W * MM, (h_mm + 32) * MM))
    ax = axes_mm(fig, 20, 18, W - 46, h_mm)
    ax.set_title(title, loc="left", pad=8)
    cax = axes_mm(fig, W - 22, 18, 3, h_mm)
    return fig, ax, cax


# ---------------------------------------------------------------- maps ---

def sst():
    f = ds.temp.isel(ocean_time=0, s_rho=-1).values
    lo, hi = np.floor(np.nanpercentile(f[ocean], 1)), np.ceil(np.nanpercentile(f[ocean], 99))
    fig, ax, (w, h) = map_figure(f"Sea surface temperature, {DATE} {HOUR}")
    pm = mesh(ax, g, f, cmap=cmocean.cm.thermal, norm=Normalize(lo, hi))
    map_axes(ax, g)
    colorbar(fig, pm, w, "SST (°C)")
    save(fig, "sst")


def sss():
    f = ds.salt.isel(ocean_time=0, s_rho=-1).values
    lo, hi = np.nanpercentile(f[ocean], [1, 99])
    fig, ax, (w, h) = map_figure(f"Sea surface salinity, {DATE} {HOUR}")
    pm = mesh(ax, g, f, cmap=cmocean.cm.haline, norm=Normalize(np.floor(lo * 10) / 10, np.ceil(hi * 10) / 10))
    map_axes(ax, g)
    colorbar(fig, pm, w, "SSS (g kg$^{-1}$)")
    save(fig, "sss")


def currents():
    u = ds.u_eastward.isel(ocean_time=0, s_rho=-1).values
    v = ds.v_northward.isel(ocean_time=0, s_rho=-1).values
    fig, ax, (w, h) = map_figure(f"Surface current, {DATE} {HOUR}")
    pm = mesh(ax, g, np.hypot(u, v), cmap=cmocean.cm.speed, norm=Normalize(0, 1.0))
    vectors(ax, g, u, v, every=12, scale=12, key=0.5, key_pos=(0.80, 0.04), key_size=10)
    map_axes(ax, g)
    colorbar(fig, pm, w, "Surface current (m s$^{-1}$)", extend="max")
    save(fig, "currents")


def surface_ro():
    """Surface zeta / f on psi-points, land NaN."""
    f_psi = xgrid.interp(xgrid.interp(ds.f, "X"), "Y")
    ro = (ds.xroms.vort.isel(ocean_time=0, s_w=-2) / f_psi).values
    return np.where(g.mask_psi.values == 1, ro, np.nan)


def vorticity():
    ro = surface_ro()
    hi = np.nanpercentile(abs(ro), 99)
    fig, ax, (w, h) = map_figure(f"Surface relative vorticity ζ / f, {DATE} {HOUR}")
    pm = ax.pcolormesh(g.lon_psi, merc(g.lat_psi), ro, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -hi, hi),
                       shading="nearest", rasterized=True)
    map_axes(ax, g)
    colorbar(fig, pm, w, "ζ / f   (> 0 cyclonic in the southern hemisphere)", extend="both")
    save(fig, "vorticity")


def submesoscale():
    """North Tasman zoom: zeta / f with SST contours; the eddies between the mesoscale eddies."""
    lon, lat = (163.5, 171.5), (-38.0, -32.0)
    ro = surface_ro()
    sst = np.where(ocean, ds.temp.isel(ocean_time=0, s_rho=-1).values, np.nan)
    fig, ax, (w, h) = map_figure(f"Submesoscale eddies: ζ / f and SST fronts, {DATE} {HOUR}", lon, lat)
    pm = ax.pcolormesh(g.lon_psi, merc(g.lat_psi), ro, cmap=cmocean.cm.balance, norm=TwoSlopeNorm(0, -0.5, 0.5),
                       shading="nearest", rasterized=True)
    ax.contour(g.lon_rho, merc(g.lat_rho), sst, levels=np.arange(5, 25, 0.5), colors=INK, linewidths=0.4)
    ax.text(0.02, 0.02, "contours: SST every 0.5 °C", transform=ax.transAxes, path_effects=HALO)
    map_axes(ax, g, lon=lon, lat=lat)
    colorbar(fig, pm, w, "ζ / f   (> 0 cyclonic)", extend="both")
    save(fig, "submesoscale")


# ------------------------------------------------------------ sections ---

def temp_section():
    sec = np.where(ocean[j], ds.temp.isel(ocean_time=0, eta_rho=j).values, np.nan)
    z = -ds.z_rho.isel(ocean_time=0, eta_rho=j).values
    x = np.broadcast_to(g.lon_rho.values[j], z.shape)
    fig, ax, cax = section_figure(f"Temperature along {lat_label(SECTION_LAT)}, {DATE} {HOUR}")
    pm = ax.pcolormesh(x, z, sec, cmap=cmocean.cm.thermal, norm=Normalize(0, np.ceil(np.nanmax(sec))),
                       shading="gouraud", rasterized=True)
    section_axes(ax, g)
    depth_axis(ax, float(np.nanmax(z[0])))
    cb = fig.colorbar(pm, cax=cax)
    cb.set_label("Temperature (°C)")
    save(fig, "temp_section")


def n2_section():
    n2 = ds.xroms.N2.isel(ocean_time=0, eta_rho=j).values                 # (s_w, xi)
    sec = np.log10(np.clip(np.where(ocean[j], n2, np.nan), 1e-8, None))
    z = -ds.z_w.isel(ocean_time=0, eta_rho=j).values
    x = np.broadcast_to(g.lon_rho.values[j], z.shape)
    fig, ax, cax = section_figure(f"Buoyancy frequency N² along {lat_label(SECTION_LAT)}, {DATE} {HOUR}")
    pm = ax.pcolormesh(x[1:-1], z[1:-1], sec[1:-1], cmap=cmocean.cm.dense, norm=Normalize(-5.5, -3),
                       shading="gouraud", rasterized=True)
    section_axes(ax, g)
    depth_axis(ax, float(np.nanmax(z[0])))
    cb = fig.colorbar(pm, cax=cax, extend="both")
    cb.set_label("log$_{10}$ N² (s$^{-2}$)")
    save(fig, "n2_section")


# --------------------------------------------------------------- tides ---

def tides():
    """Hourly depth-mean northward velocity and sea level at a Cook Strait point, 14 to 16 January."""
    point = (174.6, -41.4)
    d = (g.lon_rho.values - point[0]) ** 2 + (g.lat_rho.values - point[1]) ** 2
    d[~ocean] = np.inf
    jj, ii = np.unravel_index(np.argmin(d), d.shape)
    s = xr.open_dataset(RUN)[["zeta", "vbar_northward"]].isel(eta_rho=jj, xi_rho=ii)
    s = s.sel(ocean_time=slice("2026-01-14", "2026-01-16T23:00")).load()

    fig = plt.figure(figsize=(W * MM, 78 * MM))
    ax = axes_mm(fig, 20, 26, W - 42, 42)
    ax.set_title(f"Tidal current in Cook Strait ({point[0]:g}°E, {abs(point[1]):g}°S), hourly", loc="left", pad=8)
    ax.plot(s.ocean_time, s.vbar_northward, color="#2a78d6", lw=1.6, label="depth-mean northward velocity")
    ax.axhline(0, color=INK2, lw=0.6)
    ax.set_ylabel("Velocity (m s$^{-1}$)")
    ax_z = ax.twinx()
    ax_z.plot(s.ocean_time, s.zeta, color=ACCENT, lw=1.6, label="sea level")
    ax_z.set_ylabel("Sea level (m)", color=ACCENT)
    ax_z.tick_params(axis="y", colors=ACCENT)
    ax_z.spines["top"].set_visible(False)
    ax.axvspan(np.datetime64(DATE), np.datetime64(DATE) + np.timedelta64(1, "D"), color=INK, alpha=0.06, lw=0)
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=(0, 12)))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d Jan\n%H:%M"))
    ax.set_xlim(s.ocean_time.values[0], s.ocean_time.values[-1])
    tidy(ax)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax_z.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", bbox_to_anchor=(0, -0.42), ncol=2, frameon=False)
    save(fig, "tides")


if __name__ == "__main__":
    for make in (sst, sss, currents, vorticity, submesoscale, temp_section, n2_section, tides):
        make()
