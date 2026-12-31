#!/usr/bin/env python3
"""Figure and table of the paper from the results of rim_sensitivity.py.

    python summary.py [folder of the results] [folder to write in]
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
NAMES = {"Chaiten": "Chaitén", "Ambrym inner": "Ambrym, inner", "Ambrym outer": "Ambrym, outer"}
RIMS = {"automatic": "automatic", "crest": "crest or wall top", "foot": "foot of the wall", "divide": "drainage divide"}
SHADES = {3: ("#B9D3EA", 7.5), 2: ("#5B9BD0", 5.0), 1: ("#1F4E79", 2.4)}  # colour, width by SD of the displacement


def r2(y, x):
    return np.corrcoef(x, y)[0, 1] ** 2


def read(folder):
    s = pd.read_csv(folder / "sensitivity.csv")
    start = s[s.kind == "resampled"].set_index("structure")
    draws = pd.read_csv(next(folder.glob("sensitivity_draws.csv*")))
    draws = draws[draws.parts == 24]
    rows = []
    for name, b in start.iterrows():
        row = {"name": name, "rim": RIMS[b.position], "pixels": 1000 * b.deq_km / b.cell_m}
        for sd in (1, 2, 3):
            q = draws[(draws.structure == name) & (draws.sigma_cells == sd)]
            for short, key in (("A", "area_km2"), ("D", "deq_km"), ("d", "depth_m"), ("V", "volume_km3")):
                row[short, sd] = np.percentile(100 * (q[key] / b[key] - 1), (5, 50, 95))
            if sd == 2:
                row["r2_area"], row["r2_rim"] = r2(q.volume_km3, q.area_km2), r2(q.volume_km3, q.z_rim_m)
        row["half"] = (row["V", 2][2] - row["V", 2][0]) / 2
        rows.append(row)
    return sorted(rows, key=lambda r: r["half"])


def figure(rows):
    plt.rcParams.update({"font.size": 9, "axes.labelsize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 8,
                         "legend.title_fontsize": 8, "legend.frameon": False, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.linewidth": 0.8, "axes.axisbelow": True})
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.05, 5.3), sharey=True, layout="constrained", gridspec_kw={"width_ratios": [2.6, 1]})
    for i, r in enumerate(rows):
        for sd in (3, 2, 1):
            colour, width = SHADES[sd]
            a.plot([r["V", sd][0], r["V", sd][2]], [i, i], color=colour, lw=width, solid_capstyle="butt", zorder=5 - sd)
        a.plot(r["V", 2][1], i, "o", ms=3.6, mfc="white", mec="black", mew=0.7, zorder=6)
    a.axvline(0, color="#6B6B6B", lw=0.7, zorder=0)
    a.set(ylim=(-0.7, len(rows) - 0.3), xlim=(-42, 70), xticks=range(-40, 71, 20),
          xlabel="Change in caldera volume (%)", ylabel="Structure (equivalent diameter in pixels)")
    a.set_yticks(range(len(rows)), [f"{NAMES.get(r['name'], r['name'])} ({r['pixels']:.0f})" for r in rows])
    keys = [plt.Line2D([], [], color=SHADES[k][0], lw=SHADES[k][1], label=f"{k} pixel{'s' if k > 1 else ''}") for k in (1, 2, 3)]
    keys.append(plt.Line2D([], [], marker="o", ls="", ms=3.6, mfc="white", mec="black", mew=0.7, label="median, 2 pixels"))
    a.legend(handles=keys, title="5th–95th percentile,\ndisplacement (SD)", loc="lower right", alignment="left")
    y = np.arange(len(rows))
    area, rim = [r["r2_area"] for r in rows], [r["r2_rim"] for r in rows]
    b.hlines(y, area, rim, color="#C9C9C9", lw=0.8, zorder=1)
    b.plot(rim, y, "o", ms=4.5, color="#1F4E79", label="$z_{rim}$")
    b.plot(area, y, "s", ms=4.3, mfc="white", mec="#B5530A", mew=1.1, label="area")
    b.set(xlim=(-0.06, 1.06), xlabel="Variance of the volume\nexplained by one variable ($R^2$)")
    b.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0", "0.25", "0.5", "0.75", "1"])
    b.tick_params(axis="y", length=0)
    b.legend(loc="lower center", bbox_to_anchor=(0.6, 1.0), ncols=2, handletextpad=0.2, columnspacing=0.9)
    for ax in (a, b):
        ax.grid(axis="x", color="#E3E3E3", lw=0.5)
    a.text(-0.36, 1.02, "a", transform=a.transAxes, fontsize=10, weight="bold")
    b.text(-0.10, 1.02, "b", transform=b.transAxes, fontsize=10, weight="bold")
    return fig


def table(rows):
    def span(p):
        return f"{p[0]:+.1f} / {p[2]:+.1f}".replace("-", "−")
    return pd.DataFrame([{
        "Structure": NAMES.get(r["name"], r["name"]), "Reference rim": r["rim"], "Deq (px)": f"{r['pixels']:.0f}",
        "ΔA, 2 px (%)": span(r["A", 2]), "Δd, 2 px (%)": span(r["d", 2]), "ΔV, 1 px (%)": span(r["V", 1]), "ΔV, 2 px (%)": span(r["V", 2]),
        "Median ΔV, 2 px (%)": f"{r['V', 2][1]:+.1f}".replace("-", "−"), "ΔV, 3 px (%)": span(r["V", 3]),
        "R², area": f"{r['r2_area']:.2f}", "R², z_rim": f"{r['r2_rim']:.2f}"} for r in rows[::-1]])


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results"
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else source
    rows = read(source)
    table(rows).to_csv(target / "TableS4_rim_sensitivity.csv", index=False)
    figure(rows).savefig(target / "Fig7_rim_sensitivity.png", dpi=400)
