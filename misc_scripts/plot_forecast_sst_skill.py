#!/usr/bin/env python
"""Skill of the forecast sea surface temperature against satellite SST (OSTIA), 1 to 14 November 2026.

Usage (moana_python environment):   python misc_scripts/plot_forecast_sst_skill.py
Writes "post-processing figs/forecast_sst_skill_2026-11-01_2026-11-14.png" and prints the numbers.
Needs the OSTIA file from scripts/download_sst_obs.py.

Panels (one point per day, area-weighted over the open sea of the model grid)
  a  mean SST of the model and of OSTIA
  b  error of the model: bias and root-mean-square error (RMSE), and the RMSE of persistence.
     Persistence is the baseline forecast "SST stays as OSTIA had it on 1 November", the start day.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from forecast_figs_common import DAYS, RUN_DAYS, RUN_NAME, model_sst, ostia_on_grid
from run_figs_common import ACCENT, FIG_W, INK, INK2, MM, axes_mm, load_grid, panel_label, save, suptitle, tidy

BLUE = "#2a78d6"

g = load_grid()
model = model_sst()
obs = ostia_on_grid(g)

# area weights of the cells that are sea in the model and have OSTIA data on all days
sea = (g.mask_rho.values == 1) & np.isfinite(obs).all(axis=0)
weight = np.where(sea, 1 / (g.pm * g.pn).values, 0)
weight = weight / weight.sum()


def mean(field):
    """Area-weighted mean over the sea of each day of a (day, eta_rho, xi_rho) field."""
    return np.nansum(field * weight, axis=(1, 2))


mean_model = mean(model)
mean_obs = mean(obs)
bias = mean(model - obs)
rmse = np.sqrt(mean((model - obs) ** 2))
rmse_persistence = np.sqrt(mean((obs[0] - obs) ** 2))

print("day          model   OSTIA    bias    RMSE   RMSE of persistence (°C)")
for k, day in enumerate(RUN_DAYS):
    print(f"{day}  {mean_model[k]:6.2f}  {mean_obs[k]:6.2f}  {bias[k]:+6.2f}  {rmse[k]:6.2f}  {rmse_persistence[k]:6.2f}")

days = pd.to_datetime(RUN_DAYS)
fig = plt.figure(figsize=(FIG_W * MM, 70 * MM))
ax_a = axes_mm(fig, 14, 12, 72, 45)
ax_b = axes_mm(fig, 102, 12, 72, 45)

ax_a.plot(days, mean_obs, color=INK, lw=1.4, marker="o", ms=3, label="Satellite (OSTIA)")
ax_a.plot(days, mean_model, color=ACCENT, lw=1.4, marker="o", ms=3, label="Model")
ax_a.set_ylabel("Mean SST (°C)")
panel_label(ax_a, "a", "Mean SST of the model domain", x=-0.12)

ax_b.axhline(0, color=INK2, lw=0.4)
ax_b.plot(days, rmse_persistence, color=INK2, lw=1.4, ls="--", marker="o", ms=3, label="RMSE of persistence from 1 Nov")
ax_b.plot(days, rmse, color=ACCENT, lw=1.4, marker="o", ms=3, label="RMSE of the model")
ax_b.plot(days, bias, color=BLUE, lw=1.4, marker="o", ms=3, label="Bias of the model (model minus OSTIA)")
ax_b.set_ylabel("Error against OSTIA (°C)")
panel_label(ax_b, "b", "Error of the model and of persistence", x=-0.12)

for ax in (ax_a, ax_b):
    ax.axvspan(pd.Timestamp(DAYS[0]) - pd.Timedelta("12h"), pd.Timestamp(DAYS[-1]) + pd.Timedelta("12h"),
               color="#f0eee8", zorder=0)
    ax.set_xticks(days[::2])
    ax.set_xticklabels([f"{d.day} Nov" for d in days[::2]])
    ax.grid(axis="y", color="#e4e2dc", lw=0.4)
    ax.legend(frameon=False, loc="upper left")
    tidy(ax)
ax_a.text(pd.Timestamp("2026-11-12"), ax_a.get_ylim()[0] + 0.03, "forecast days", ha="center", fontsize=6, color=INK2)

suptitle(fig, f"{RUN_NAME}: SST skill against satellite, daily means (UTC)", left=14)
save(fig, f"forecast_sst_skill_{RUN_DAYS[0]}_{RUN_DAYS[-1]}.png")
