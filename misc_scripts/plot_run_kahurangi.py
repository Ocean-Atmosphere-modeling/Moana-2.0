#!/usr/bin/env python
"""Is there a Kahurangi upwelling plume in the January 2026 test run?

Usage (moana_python environment):   python misc_scripts/plot_run_kahurangi.py
Writes "post-processing figs/run_kahurangi_2026-01.png".

The Kahurangi upwelling sits off Kahurangi Point (northwest South Island). South-westerly wind pushes
the surface water offshore (Ekman transport is to the left of the wind in the southern hemisphere),
cold water comes up over the shelf and the Westland / d'Urville Current carries the cold plume
north-east around Cape Farewell. The signature is a cold surface tongue leaving the coast at Kahurangi
Point, isotherms lifted towards the coast, and a lag of a day or two behind south-westerly wind.

Panels
  a  January mean SST (31 daily means) with the mean surface current and the 200 m isobath
  b  SST and surface current on the day with the largest nearshore cooling (near minus off box, boxes in a)
  c  temperature section at 40.8°S across the shelf on that day (isotherms), mean as dashed lines
  d  daily alongshore 10 m wind over the nearshore box (positive toward the north-east, upwelling
     favourable) and the nearshore-minus-offshore SST difference
"""
import cmocean
import numpy as np
import xarray as xr
from matplotlib.colors import Normalize
from matplotlib.patches import Rectangle

from run_figs_common import (FIG_W, HALO, INK, INK2, LAND, MM, ACCENT, axes_mm, colorbar, depth_axis,
                             load_grid, map_axes, merc, mesh, panel_label, plt, save, suptitle, tidy, vectors)

AVG = "/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_avg.nc"   # daily averages
QCK = "/projects/f_omg_1/moa/moana/Nikki_run/Jan26_run/moana_qck.nc"   # hourly surface fields and winds
LON = (170.0, 175.5)
LAT = (-42.2, -39.5)
NEAR = (171.8, 172.6, -41.1, -40.4)        # lon0, lon1, lat0, lat1: shelf off Kahurangi Point
OFF = (170.3, 171.3, -41.1, -40.4)         # same latitudes, deep water offshore
SECTION_LAT = -40.8
SECTION_LON = (170.8, 172.3)
COAST_DIR = np.radians(30)                 # coast runs about 30° east of north at Kahurangi Point
KAHURANGI = (172.22, -40.78)


def u_to_rho(u):
    r = np.empty((u.shape[0], u.shape[1] + 1))
    r[:, 1:-1] = 0.5 * (u[:, :-1] + u[:, 1:])
    r[:, 0], r[:, -1] = u[:, 0], u[:, -1]
    return r


def v_to_rho(v):
    r = np.empty((v.shape[0] + 1, v.shape[1]))
    r[1:-1, :] = 0.5 * (v[:-1, :] + v[1:, :])
    r[0, :], r[-1, :] = v[0, :], v[-1, :]
    return r


def box_mask(b):
    return ocean & (lon > b[0]) & (lon < b[1]) & (lat > b[2]) & (lat < b[3])


def draw_box(ax, b, label):
    ax.add_patch(Rectangle((b[0], merc(b[2])), b[1] - b[0], merc(b[3]) - merc(b[2]),
                           fc="none", ec=INK, lw=0.6, ls=":", zorder=5))
    ax.text(b[0] + 0.05, merc(b[3]) - 0.03, label, fontsize=5, va="top", path_effects=HALO, zorder=6)


# ------------------------------------------------------------------ data ---
g = load_grid()
lon, lat, h = g.lon_rho.values, g.lat_rho.values, g.h.values
ocean = g.mask_rho.values == 1
angle = g.angle.values
near, off = box_mask(NEAR), box_mask(OFF)

avg = xr.open_dataset(AVG)
sst = avg.temp.isel(s_rho=-1).values                                  # (31, eta, xi)
diff = sst[:, near].mean(1) - sst[:, off].mean(1)                     # nearshore minus offshore, per day
day = int(np.argmin(diff))                                            # strongest nearshore cooling
date = str(avg.ocean_time.values[day])[:10]

def surface_current(sel):
    """East and north surface current of a selection of the averages file (mean or one day)."""
    u = u_to_rho(sel.u.isel(s_rho=-1).values)
    v = v_to_rho(sel.v.isel(s_rho=-1).values)
    return u * np.cos(angle) - v * np.sin(angle), u * np.sin(angle) + v * np.cos(angle)


u_mean, v_mean = surface_current(avg.mean("ocean_time"))
u_day, v_day = surface_current(avg.isel(ocean_time=day))

# section at SECTION_LAT: temperature on that day and in the mean, depths from the s-coordinate
j = int(np.argmin(np.abs(lat[:, 0] - SECTION_LAT)))
i = slice(int(np.argmin(np.abs(lon[j] - SECTION_LON[0]))), int(np.argmin(np.abs(lon[j] - SECTION_LON[1]))) + 1)
hs = h[j, i]
s_rho, cs_r, hc = avg.s_rho.values[:, None], avg.Cs_r.values[:, None], float(avg.hc)
z = hs * (hc * s_rho + hs * cs_r) / (hc + hs)                         # Vtransform 2, zeta neglected
t_day = avg.temp.isel(ocean_time=day, eta_rho=j, xi_rho=i).values
t_mean = avg.temp.isel(eta_rho=j, xi_rho=i).mean("ocean_time").values
land = ~ocean[j, i]
t_day[:, land] = t_mean[:, land] = np.nan
x = np.broadcast_to(lon[j, i], z.shape)

# daily alongshore wind over the nearshore box (quicklook file is hourly)
jj, ii = np.where(near)
qck = xr.open_dataset(QCK).isel(eta_rho=slice(jj.min(), jj.max() + 1), xi_rho=slice(ii.min(), ii.max() + 1))
sub = near[jj.min():jj.max() + 1, ii.min():ii.max() + 1]
uw = qck.Uwind.values[:, sub].mean(1)
vw = qck.Vwind.values[:, sub].mean(1)
along = uw * np.sin(COAST_DIR) + vw * np.cos(COAST_DIR)
along_day = np.array([along[k * 24:(k + 1) * 24].mean() for k in range(31)])

# ---------------------------------------------------------------- figure ---
w = (FIG_W - 14 - 4 - 12) / 2
hm = w * (merc(LAT[1]) - merc(LAT[0])) / (LON[1] - LON[0])
fig = plt.figure(figsize=(FIG_W * MM, (76 + hm + 12) * MM))
ax_a = axes_mm(fig, 14, 76, w, hm)
ax_b = axes_mm(fig, 14 + w + 12, 76, w, hm)
ax_c = axes_mm(fig, 14, 16, w, 36)
ax_d = axes_mm(fig, 14 + w + 12, 16, w - 9, 36)

norm = Normalize(14, 20)
for ax, field in ((ax_a, sst.mean(0)), (ax_b, sst[day])):
    pm = mesh(ax, g, field, cmap=cmocean.cm.thermal, norm=norm)
    ax.contour(lon, merc(lat), np.where(ocean, h, np.nan), levels=[200], colors=INK, linewidths=0.4,
               linestyles="--")
    ax.plot(*KAHURANGI, marker="o", ms=2.5, color=ACCENT, mec=INK, mew=0.3, zorder=6)
    ax.text(KAHURANGI[0] + 0.1, merc(KAHURANGI[1]) - 0.05, "Kahurangi Pt", fontsize=5, va="top",
            path_effects=HALO, zorder=6)
    ax.text(0.02, 0.02, "dashed: 200 m isobath", transform=ax.transAxes, fontsize=5.5, path_effects=HALO)
vectors(ax_a, g, u_mean, v_mean, every=3, scale=6, key=0.3)
vectors(ax_b, g, u_day, v_day, every=3, scale=6, key=0.3)
draw_box(ax_a, NEAR, "near")
draw_box(ax_a, OFF, "off")
map_axes(ax_a, g, lon=LON, lat=LAT)
map_axes(ax_b, g, lon=LON, lat=LAT, lat_labels=False)
colorbar(fig, pm, (14, 65, 2 * w + 12, 1.8), "Sea surface temperature (°C)", extend="both")

# c: section
cf = ax_c.contourf(x, -z, t_day, levels=np.arange(8, 20.01, 0.5), cmap=cmocean.cm.thermal, extend="both")
cs = ax_c.contour(x, -z, t_day, levels=np.arange(8, 20.01, 1), colors=INK, linewidths=0.3)
ax_c.clabel(cs, fontsize=4.5, fmt="%g")
ax_c.contour(x, -z, t_mean, levels=np.arange(8, 20.01, 1), colors="white", linewidths=0.3, linestyles="--")
ax_c.fill_between(lon[j, i], np.where(land, 0, hs), 1e4, color=LAND, zorder=2)
ax_c.set_facecolor(LAND)
depth_axis(ax_c, 600, ticks=(0, 50, 100, 200, 400, 600))
ax_c.set_xlim(*SECTION_LON)
ax_c.set_xticks(np.arange(171, 172.3, 0.5))
ax_c.set_xticklabels([f"{v:g}°E" for v in np.arange(171, 172.3, 0.5)])
ax_c.text(0.02, 0.04, f"solid: {date}, dashed white: January mean", transform=ax_c.transAxes, fontsize=5.5,
          path_effects=HALO)
tidy(ax_c)
ax_a.plot(SECTION_LON, [merc(SECTION_LAT)] * 2, color=INK, lw=0.8, zorder=6)
ax_a.text(SECTION_LON[0] - 0.05, merc(SECTION_LAT), "c", fontsize=6, fontweight="bold", ha="right",
          va="center", path_effects=HALO, zorder=6)

# d: wind and SST difference
days = np.arange(1, 32)
ax_d.bar(days, along_day, color=np.where(along_day > 0, ACCENT, INK2), width=0.8)
ax_d.axhline(0, color=INK2, lw=0.4)
ax_d.set_ylabel("Alongshore wind (m s$^{-1}$)\npositive toward NE")
ax_d.set_xlabel("Day of January 2026")
ax_d.set_xlim(0.3, 31.7)
ax_d.set_xticks([1, 5, 10, 15, 20, 25, 31])
ax_t = ax_d.twinx()
ax_t.plot(days, diff, color=INK, lw=0.8, marker=".", ms=2.5)
ax_t.axvline(day + 1, color=INK, lw=0.4, ls=":")
ax_t.set_ylabel("SST near − off (°C)")
for a in (ax_d, ax_t):
    a.spines["top"].set_visible(False)
ax_t.spines["right"].set_color(INK)
ax_d.spines["right"].set_visible(False)

panel_label(ax_a, "a", "January mean SST and surface current")
panel_label(ax_b, "b", f"SST and surface current on {date}, day of largest nearshore cooling")
panel_label(ax_c, "c", f"Temperature across the shelf at {abs(SECTION_LAT):g}°S")
panel_label(ax_d, "d", "Alongshore wind (bars) and nearshore cooling (line)")
suptitle(fig, "Moana test run (Nikki_run, no rivers): Kahurangi upwelling check, January 2026", left=14)
save(fig, "run_kahurangi_2026-01.png")

print(f"strongest nearshore cooling on {date}: {diff[day]:.2f} °C;  mean {diff.mean():.2f} °C")
print("daily alongshore wind (m/s):", np.round(along_day, 1))
lag = [np.corrcoef(along_day[:31 - k], diff[k:])[0, 1] for k in range(4)]
print("correlation of SST difference with wind at lag 0..3 days:", np.round(lag, 2))
