#!/usr/bin/env python
"""The Kahurangi upwelling circulation in the January 2026 test run: vertical velocity and the cross-shelf cell.

Usage (moana_python environment):   python misc_scripts/plot_run_upwelling.py
Writes "post-processing figs/run_upwelling_2026-01.png".

Upwelling is a vertical circulation: the wind drives the surface layer offshore, water rises over the
shelf and flows onshore underneath. This script shows it two ways, for the 13 January event (the day of
largest nearshore cooling in plot_run_kahurangi.py) and for the January mean.

Panels
  a, c  vertical velocity w averaged between 20 and 100 m depth and over 3 x 3 cells (m per day,
        red = rising), with the surface current and the 200 m isobath; the line is the section of b, d
  b, d  cross-shelf section at 40.8°S: colour is the cross-shelf velocity (positive toward the coast,
        i.e. toward the south-east, across the north-east running isobaths),
        black lines are isotherms, arrows are (cross-shelf velocity, w) drawn with the true geometry of
        the section, so they follow the water. Linear depth axis to 300 m.
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize

from run_figs_common import (ACCENT, FIG_W, HALO, INK, LAND, MM, axes_mm, colorbar, load_grid, map_axes,
                             merc, mesh, panel_label, plt, save, suptitle, tidy, vectors)

AVG = "/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_avg.nc"   # daily averages
DAY = "2026-01-13"
LON = (170.5, 174.0)
LAT = (-41.6, -39.8)
W_LAYER = (20, 100)                        # depth range (m) over which w is averaged for the maps
SECTION_LAT = -40.8
SECTION_LON = (171.2, 172.3)
SECTION_DEPTH = 300
COAST_DIR = np.radians(45)                 # coast and 200 m isobath run north-east (45°) south of Kahurangi Point
ONSHORE = COAST_DIR + np.pi / 2            # toward the land: 135°, south-east
KAHURANGI = (172.22, -40.78)


def u_to_rho(u):
    r = np.empty(u.shape[:-1] + (u.shape[-1] + 1,))
    r[..., 1:-1] = 0.5 * (u[..., :-1] + u[..., 1:])
    r[..., 0], r[..., -1] = u[..., 0], u[..., -1]
    return r


def v_to_rho(v):
    r = np.empty(v.shape[:-2] + (v.shape[-2] + 1, v.shape[-1]))
    r[..., 1:-1, :] = 0.5 * (v[..., :-1, :] + v[..., 1:, :])
    r[..., 0, :], r[..., -1, :] = v[..., 0, :], v[..., -1, :]
    return r


def rotate(u, v):
    """Grid-aligned (u, v) on rho-points to (east, north)."""
    return u * np.cos(angle) - v * np.sin(angle), u * np.sin(angle) + v * np.cos(angle)


def z_levels(hh, s, cs, hc):
    """Depths (negative) of s-levels for bottom depth hh (Vtransform 2, zeta neglected)."""
    return hh * (hc * s[:, None] + hh * cs[:, None]) / (hc + hh)


def smooth3(f):
    """3 x 3 running mean of a 2-D field, NaNs ignored (the daily w is noisy at the grid scale)."""
    tot, cnt = np.zeros_like(f), np.zeros_like(f)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            r = np.roll(np.roll(f, dj, axis=0), di, axis=1)
            ok = np.isfinite(r)
            tot[ok] += r[ok]
            cnt += ok
    with np.errstate(invalid="ignore"):
        return np.where(np.isfinite(f), tot / cnt, np.nan)


def w_layer(w, zw):
    """w (levels, cells) averaged over the W_LAYER depth range; NaN where the column is shallower."""
    inside = (zw < -W_LAYER[0]) & (zw > -W_LAYER[1])
    out = np.where(inside, w, np.nan)
    with np.errstate(all="ignore"):
        out = np.nanmean(out, axis=0)
    out[hh.ravel() < W_LAYER[1]] = np.nan
    return out


# ------------------------------------------------------------------ data ---
g = load_grid()
lon, lat, h = g.lon_rho.values, g.lat_rho.values, g.h.values
ocean = g.mask_rho.values == 1
angle = g.angle.values
avg = xr.open_dataset(AVG)
hc, s_rho, cs_r, s_w, cs_w = float(avg.hc), avg.s_rho.values, avg.Cs_r.values, avg.s_w.values, avg.Cs_w.values
cases = {"day": avg.sel(ocean_time=DAY).mean("ocean_time"), "mean": avg.mean("ocean_time")}

# maps: w over the layer in the zoom window, surface current
win = (lat > LAT[0] - 0.2) & (lat < LAT[1] + 0.2) & (lon > LON[0] - 0.2) & (lon < LON[1] + 0.2)
jj, ii = np.where(win)
eta, xi = slice(jj.min(), jj.max() + 1), slice(ii.min(), ii.max() + 1)
hh = h[eta, xi]
zw = z_levels(hh.ravel(), s_w, cs_w, hc)                              # (51, cells)
maps = {}
for name, sel in cases.items():
    w = sel.w.isel(eta_rho=eta, xi_rho=xi).values.reshape(len(s_w), -1)
    wl = np.full(h.shape, np.nan)
    wl[eta, xi] = smooth3(w_layer(w, zw).reshape(hh.shape)) * 86400  # m/day
    ue, vn = rotate(u_to_rho(sel.u.isel(s_rho=-1).values), v_to_rho(sel.v.isel(s_rho=-1).values))
    maps[name] = (wl, ue, vn)

# sections at SECTION_LAT
j = int(np.argmin(np.abs(lat[:, 0] - SECTION_LAT)))
i = slice(int(np.argmin(np.abs(lon[j] - SECTION_LON[0]))), int(np.argmin(np.abs(lon[j] - SECTION_LON[1]))) + 1)
hs = h[j, i]
z = z_levels(hs, s_rho, cs_r, hc)                                    # (50, n) depths of rho levels
x = np.broadcast_to(lon[j, i], z.shape)
land = ~ocean[j, i]
secs = {}
for name, sel in cases.items():
    u = u_to_rho(sel.u.isel(eta_u=j).values)[:, i]
    v = sel.v.isel(eta_v=[j - 1, j]).mean("eta_v").values[:, i]
    ue, vn = u * np.cos(angle[j, i]) - v * np.sin(angle[j, i]), u * np.sin(angle[j, i]) + v * np.cos(angle[j, i])
    cross = ue * np.sin(ONSHORE) + vn * np.cos(ONSHORE)               # positive toward the coast
    ww = sel.w.isel(eta_rho=j, xi_rho=i).values
    w = 0.5 * (ww[1:] + ww[:-1])                                       # w on rho levels
    t = sel.temp.isel(eta_rho=j, xi_rho=i).values
    for f in (cross, w, t):
        f[:, land] = np.nan
    secs[name] = (cross, w, t)

# ---------------------------------------------------------------- figure ---
CB = 27                                                              # mm between a map and the section: colourbar + labels
wm = (FIG_W - 14 - CB - 12 - 4) / 2                                  # map and section width
hm = wm * (merc(LAT[1]) - merc(LAT[0])) / (LON[1] - LON[0])
hs_ax = 38
row = {"day": 16 + hs_ax + 16, "mean": 16}
fig = plt.figure(figsize=(FIG_W * MM, (row["day"] + hs_ax + 14) * MM))
x_b = 14 + wm + CB
axes = {name: (axes_mm(fig, 14, bottom + (hs_ax - hm) / 2, wm, hm), axes_mm(fig, x_b, bottom, wm, hs_ax))
        for name, bottom in row.items()}

norm_w = Normalize(-10, 10)
norm_c = Normalize(-0.15, 0.15)
sec_m_per_deg = 111e3 * np.cos(np.radians(SECTION_LAT))
arrow_aspect = (SECTION_LON[1] - SECTION_LON[0]) * sec_m_per_deg / SECTION_DEPTH * (hs_ax / wm)
for name, (ax_m, ax_s) in axes.items():
    wl, ue, vn = maps[name]
    pm_w = mesh(ax_m, g, wl, cmap=cmocean.cm.balance, norm=norm_w)
    ax_m.contour(lon, merc(lat), np.where(ocean, h, np.nan), levels=[200], colors=INK, linewidths=0.4,
                 linestyles="--")
    vectors(ax_m, g, ue, vn, every=3, scale=6, key=0.3, key_pos=(0.80, 0.06))
    ax_m.plot(SECTION_LON, [merc(SECTION_LAT)] * 2, color=INK, lw=0.9, zorder=6)
    ax_m.plot(*KAHURANGI, marker="o", ms=2.5, color=ACCENT, mec=INK, mew=0.3, zorder=6)
    ax_m.text(KAHURANGI[0] + 0.08, merc(KAHURANGI[1]) - 0.04, "Kahurangi Pt", fontsize=5, va="top",
              path_effects=HALO, zorder=6)
    ax_m.text(0.02, 0.02, "dashed: 200 m isobath; line: section", transform=ax_m.transAxes, fontsize=5.5,
              path_effects=HALO)
    map_axes(ax_m, g, lon=LON, lat=LAT)

    cross, w, t = secs[name]
    pm_c = ax_s.pcolormesh(x, -z, cross, cmap=cmocean.cm.balance, norm=norm_c, shading="gouraud",
                           rasterized=True)
    cs = ax_s.contour(x, -z, t, levels=np.arange(8, 20.01, 1), colors=INK, linewidths=0.3)
    ax_s.clabel(cs, fontsize=4.5, fmt="%g")
    sl = np.s_[1::3, ::2]                                            # skip the top level: it crowds the coast
    q = ax_s.quiver(x[sl], -z[sl], cross[sl], w[sl] * arrow_aspect, scale=1.6, scale_units="width",
                    width=0.003, headwidth=3.5, headlength=4, color=INK, zorder=4)
    ax_s.quiverkey(q, 0.88, 0.08, 0.1, "0.1 m s$^{-1}$", labelpos="E", coordinates="axes",
                   fontproperties={"size": 5.5}, labelsep=0.03)
    ax_s.fill_between(lon[j, i], np.where(land, 0, hs), 1e4, color=LAND, zorder=2)
    ax_s.set_facecolor(LAND)
    ax_s.set_ylim(SECTION_DEPTH, 0)
    ax_s.set_ylabel("Depth (m)")
    ax_s.set_xlim(*SECTION_LON)
    ax_s.set_xticks(np.arange(171.25, 172.3, 0.25))
    ax_s.set_xticklabels([f"{v:g}°E" for v in np.arange(171.25, 172.3, 0.25)])
    ax_s.text(0.02, 0.04, "arrows: cross-shelf and vertical velocity, true geometry", transform=ax_s.transAxes,
              fontsize=5.5, path_effects=HALO)
    tidy(ax_s)
    bottom = row[name]
    colorbar(fig, pm_w, (14 + wm + 2, bottom + (hs_ax - hm) / 2, 1.8, hm),
             f"w, {W_LAYER[0]} to {W_LAYER[1]} m (m day$^{{-1}}$)", orientation="vertical", extend="both")
    colorbar(fig, pm_c, (x_b + wm + 2, bottom, 1.8, hs_ax), "Cross-shelf velocity, onshore > 0 (m s$^{-1}$)",
             orientation="vertical", extend="both")

panel_label(axes["day"][0], "a", f"Vertical velocity over the shelf, {DAY}")
panel_label(axes["day"][1], "b", f"Cross-shelf section at {abs(SECTION_LAT):g}°S, {DAY}")
panel_label(axes["mean"][0], "c", "Vertical velocity over the shelf, January mean")
panel_label(axes["mean"][1], "d", f"Cross-shelf section at {abs(SECTION_LAT):g}°S, January mean")
suptitle(fig, "Moana test run (Nikki_run, no rivers): Kahurangi upwelling circulation, January 2026", left=14)
save(fig, "run_upwelling_2026-01.png")

for name in cases:
    wl = maps[name][0]
    shelf = ocean & (lon > 171.5) & (lon < 172.6) & (lat > -41.1) & (lat < -40.4) & (h > W_LAYER[1])
    cross, w, t = secs[name]
    print(f"{name}: w over Kahurangi shelf mean {np.nanmean(wl[shelf]):.1f} max {np.nanmax(wl[shelf]):.1f} m/day;"
          f"  section surface cross-shelf {np.nanmean(cross[-1]):+.3f} m/s, bottom {np.nanmean(cross[0]):+.3f} m/s")
