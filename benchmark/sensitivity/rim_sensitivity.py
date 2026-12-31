#!/usr/bin/env python3
"""How much do depth and volume change if the rim is not exactly where it is?

Every reference rim of the benchmark is moved at random, many times, and
measured each time with the functions of the app. Nobody traces anything: this
is a simulation, not a test of how operators differ.

A rim is moved along its outward normal by d(s), a random function of the
position s along the rim: Gaussian, mean zero, standard deviation sigma (in
cells), autocorrelation exp(-(ds)^2 / (2 L^2)), closed on itself. The seed is
fixed: the same input gives the same output. One more series moves the whole
rim outwards or inwards by a constant distance, with nothing random.

Started by run.sh, inside the container.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

SEED = 20261231
SIGMAS = (1.0, 2.0, 3.0)      # cells
PARTS = 24                    # L = perimeter / PARTS
CHECK_PARTS = (12, 48)        # other values of L, at CHECK_SIGMA only
CHECK_SIGMA = 2.0
OFFSETS = (-3, -2, -1, 1, 2, 3)  # cells, positive outwards
STEP = 0.5                    # cells between two points of a moved rim
MARGIN = 40                   # cells kept around the rim
QUANTITIES = ("area_km2", "deq_km", "z_rim_m", "depth_m", "depth_max_min_m", "volume_km3")


def even_points(rc, step=STEP):
    """Points at the same distance along a closed outline."""
    closed = np.vstack([rc, rc[:1]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(closed, axis=0).T))]
    n = max(int(round(s[-1] / step)), 48)
    at = np.arange(n) * s[-1] / n
    return np.c_[np.interp(at, s, closed[:, 0]), np.interp(at, s, closed[:, 1])], float(s[-1])


def smooth(values, width):
    """Gaussian smoothing on a closed line; width in number of points."""
    f = np.fft.rfftfreq(len(values))
    return np.fft.irfft(np.fft.rfft(values, axis=0) * np.exp(-2 * (np.pi * f * width) ** 2).reshape(-1, *[1] * (values.ndim - 1)),
                        len(values), axis=0)


def outward_normals(points):
    # directions are read on an outline smoothed over 2 cells: the steps of an
    # automatic rim, which follows the cells, are not directions of the rim
    line = smooth(points, 2.0 / STEP)
    t = np.roll(line, -1, 0) - np.roll(line, 1, 0)
    n = np.c_[t[:, 1], -t[:, 0]] / np.maximum(np.hypot(*t.T), 1e-12)[:, None]
    r, c = points.T
    turn = np.sum(r * np.roll(c, -1) - c * np.roll(r, -1))
    return n if turn > 0 else -n


def random_shifts(rng, n, perimeter, parts, count):
    """count random functions with unit standard deviation, one for each row."""
    length = perimeter / parts / (perimeter / n)            # L, in points
    f = np.fft.rfftfreq(n)
    amplitude = np.exp(-(np.pi * f * length) ** 2)          # square root of the spectrum
    weight = np.full(len(f), 2.0)
    weight[0] = 1.0
    if n % 2 == 0:
        weight[-1] = 1.0
    sd = np.sqrt(np.sum(weight * amplitude ** 2) / n)       # of the filtered white noise
    noise = rng.standard_normal((count, n))
    return np.fft.irfft(np.fft.rfft(noise, axis=1) * amplitude, n, axis=1) / sd


def fill(rc, shape):
    """The cells whose centre is inside an outline: as contour_to_mask of the
    app, whose time grows with cells x points and is hours on a large caldera."""
    p, q = rc, np.roll(rc, -1, 0)
    down = p[:, 0] > q[:, 0]
    p, q = np.where(down[:, None], q, p), np.where(down[:, None], p, q)
    first, last = np.ceil(p[:, 0]).astype(int), np.ceil(q[:, 0]).astype(int)
    count = last - first
    side = np.repeat(np.arange(len(p)), count)
    row = np.arange(len(side)) - np.repeat(np.cumsum(count) - count, count) + first[side]
    col = p[side, 1] + (row - p[side, 0]) * (q[side, 1] - p[side, 1]) / (q[side, 0] - p[side, 0])
    crossed = np.zeros((shape[0], shape[1] + 1), dtype=np.int32)
    ok = (row >= 0) & (row < shape[0])
    np.add.at(crossed, (row[ok], np.clip(np.ceil(col[ok]), 0, shape[1]).astype(int)), 1)
    return np.cumsum(crossed, axis=1)[:, :-1] % 2 == 1


class Rim:
    def __init__(self, vu, dem, transform, nodata, rc):
        r0, c0 = np.maximum(np.floor(rc.min(0)).astype(int) - MARGIN, 0)
        r1, c1 = np.ceil(rc.max(0)).astype(int) + MARGIN + 1
        self.vu, self.transform, self.nodata = vu, transform, nodata
        self.dem = dem[r0:r1, c0:c1]                        # quantities only depend on the cells near the rim
        self.rc = rc - (r0, c0)
        self.app_mask = vu.contour_to_mask
        self.points, self.perimeter = even_points(self.rc)
        self.normals = outward_normals(self.points)

    def measure(self, rc, own=False):
        """own: with contour_to_mask of the app, for the rim that is not moved."""
        self.vu.contour_to_mask = self.app_mask if own else fill
        d = self.vu.caldera_volume_depth_integrated(self.dem, rc, self.transform, nodata=self.nodata)
        self.vu.contour_to_mask = self.app_mask
        if d.get("degenerate_rim"):
            return dict.fromkeys(QUANTITIES, float("nan"))
        r, c = rc.T
        area = 0.5 * abs(r @ np.roll(c, -1) - c @ np.roll(r, -1)) * self.vu.pixel_area_m2_from_transform(self.transform)
        return dict(zip(QUANTITIES, (area / 1e6, 2 * np.sqrt(area / np.pi) / 1e3, d["z_rim_ref_m"], d["depth_ref_m"],
                                     d["depth_max_min_m"], d["V_caldera_m3"] / 1e9)))

    def moved(self, shift):
        return self.points + self.normals * np.reshape(shift, (-1, 1))


def percent(values, start):
    return 100 * (np.asarray(values) - start) / start if start else np.full(len(values), np.nan)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", type=Path, required=True)
    p.add_argument("--dems", type=Path, required=True)
    p.add_argument("--rims", type=Path, required=True)
    p.add_argument("--cases", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--draws", type=int, default=500)
    a = p.parse_args()

    sys.path[:0] = [str(a.backend / "scripts"), str(Path(__file__).parent)]
    import rasterio
    import volume_unified as vu
    from compare import App

    cases = list(csv.DictReader(open(a.cases, encoding="utf-8")))
    absent = sorted({c["dem"] for c in cases if not (a.dems / c["dem"]).is_file()})
    if absent:
        raise SystemExit(f"DEMs not found in {a.dems}: {', '.join(absent)}")

    results, draws, problems, runs, start = [], [], [], {}, time.time()
    print(f"{len(cases)} structures, {a.draws} random rims for each setting\n", flush=True)
    app = App("app", a.backend.resolve(), 5103, a.work, sys.executable)
    try:
        for number, c in enumerate(cases):
            try:
                if c["dem"] not in runs:
                    run = app.prepare(a.dems / c["dem"], c["vnum"])
                    app.measure(run)
                    runs[c["dem"]] = app.out / run
                folder = runs[c["dem"]]
                source = folder / "caldera_rim_auto.geojson" if c["rim"] == "automatic" else a.rims / c["rim"]
                with rasterio.open(folder / "dem_working.tif") as f:
                    dem, transform, nodata, crs = f.read(1), f.transform, f.nodata, f.crs
                rim = Rim(vu, dem, transform, nodata, vu.load_edited_rim_contour_from_geojson(source, transform, crs, dem.shape))
                start_values = rim.measure(rim.rc, own=True)

                # the starting values must be the published ones
                for key in ("area_km2", "depth_m", "volume_km3"):
                    published = c.get(key)
                    if published:
                        half = 0.5 * 10 ** -len(published.partition(".")[2])
                        if abs(start_values[key] - float(published)) > half * 1.01 + 1e-4 * float(published):
                            problems.append(f"{c['structure']}: {key} is {start_values[key]:.5g}, published {published}")

                cell = abs(transform.a)
                base = {"structure": c["structure"], "position": c["position"], "cell_m": round(cell, 2),
                        "perimeter_cells": round(rim.perimeter, 1)}

                def add(kind, sigma, parts, values):
                    row = dict(base, kind=kind, displacement_cells=sigma, L_cells=round(rim.perimeter / parts, 1) if parts else "", n=len(values))
                    for q in QUANTITIES:
                        x = np.array([v[q] for v in values])
                        x = x[np.isfinite(x)]
                        row[q] = f"{start_values[q]:.6g}"
                        change = x - start_values[q] if q == "z_rim_m" else percent(x, start_values[q])
                        unit = "m" if q == "z_rim_m" else "pct"
                        low, middle, high = np.percentile(change, (5, 50, 95)) if len(x) else [np.nan] * 3
                        row.update({f"{q}_p05_{unit}": f"{low:.3f}", f"{q}_median_{unit}": f"{middle:.3f}", f"{q}_p95_{unit}": f"{high:.3f}"})
                    row["not_measurable"] = sum(not np.isfinite(v["volume_km3"]) for v in values)
                    results.append(row)
                    return row

                add("resampled", 0, None, [rim.measure(rim.points)])  # the points alone, not moved: must change almost nothing
                for offset in OFFSETS:
                    add("constant", offset, None, [rim.measure(rim.moved(np.full(len(rim.points), float(offset))))])
                shown = []
                for parts, sigmas in [(PARTS, SIGMAS)] + [(q, (CHECK_SIGMA,)) for q in CHECK_PARTS]:
                    shifts = random_shifts(np.random.default_rng([SEED, number, parts]), len(rim.points), rim.perimeter, parts, a.draws)
                    for sigma in sigmas:
                        values = [rim.measure(rim.moved(sigma * s)) for s in shifts]
                        row = add("random", sigma, parts, values)
                        draws += [[c["structure"], sigma, parts, i] + [f"{v[q]:.7g}" for q in QUANTITIES] for i, v in enumerate(values)]
                        if parts == PARTS:
                            shown.append(f"{sigma:.0f}: {float(row['volume_km3_p05_pct']):+.0f}..{float(row['volume_km3_p95_pct']):+.0f}%")
                print(f"{c['structure']:<14} V {start_values['volume_km3']:>8.4g} km3   change of V, by cells of displacement  {'   '.join(shown)}", flush=True)
            except (RuntimeError, OSError, ValueError, KeyError) as e:
                problems.append(f"{c['structure']}: {type(e).__name__}: {e}")
                print(f"{c['structure']:<14} ERROR", flush=True)
    finally:
        app.stop()

    if results:
        with open(a.work / "sensitivity.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(results[0]))
            w.writeheader()
            w.writerows(results)
        with open(a.work / "sensitivity_draws.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["structure", "sigma_cells", "parts", "draw", *QUANTITIES])
            w.writerows(draws)
    settings = {"seed": SEED, "draws": a.draws, "sigmas_cells": SIGMAS, "parts": PARTS, "check_parts": CHECK_PARTS,
                "step_cells": STEP, "python": sys.version.split()[0], "numpy": np.__version__, "problems": problems}
    (a.work / "settings.json").write_text(json.dumps(settings, indent=1) + "\n", encoding="utf-8")
    done = len({r["structure"] for r in results})
    print(f"\nRESULT: {done} of {len(cases)} structures, {len(problems)} problems, {(time.time() - start) / 60:.0f} minutes")
    for text in problems:
        print("  ", text)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
