#!/usr/bin/env python3
"""Readable summary of a run, for the interface and the PDF report (v0.6.0).

Usage: run_summary.py <run folder>      -> JSON on stdout

It only READS what a run has already written (metrics, rims, dem_working.tif)
and detects or measures nothing: every value shown comes from the metrics file
of volume_unified.py. What is added here is the wording (which detectors were
tried and why one was rejected), the comparison between the automatic rim and
the rim supplied by the user, and the west-east section, which is a drawing.

Files read in the run folder:
  metrics_<name>.json        values of the last measurement
  auto_result.json           copy of the metrics of the automatic rim, kept by
                             server.js because a recalculation overwrites them
  caldera_rim_auto.geojson, caldera_rim_edited.geojson, meta.json
"""
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform as warp_transform

SCHEMA = 1
NAMES = {
    "slope": "Slope-based detector",
    "contour": "Elevation contour",
    "filling": "Depression filling",
    "adaptive": "Adaptive elevation contour",
}


# ---------------------------------------------------------------- reading
def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def find_metrics(run_dir):
    legacy = run_dir / "metrics.json"
    if legacy.exists():
        return legacy
    found = sorted(run_dir.glob("metrics_*.json"))
    return found[0] if found else None


def number(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def gvp_record(vnum):
    path = Path(__file__).resolve().parent.parent / "data" / "gvp_holocene.json"
    data = read_json(path) or {}
    for rec in data.get("records", []):
        if str(rec.get("vnum")) == str(vnum):
            return rec
    return None


# ---------------------------------------------------------------- values
def values_of(metrics):
    """Values of one measurement, as written in the metrics."""
    issues = metrics["meta"].get("run_issues") or []
    depth = metrics["volume_model"]["inputs_used"]["caldera_depth"]
    if "rim_detection_failed" in issues:
        return {"rim_found": False, "measurable": False}

    area = number(metrics["morphometrics"].get("A_caldera_m2"))
    volume = number(metrics["volumes"].get("V_caldera_m3"))
    d_ref = number(depth.get("depth_ref_m"))
    fallback = bool(depth.get("fallback_used"))
    # same test as the engine: a rim that needs a fallback, or whose depth or
    # volume is nil, encloses no depression below its own rim elevation
    measurable = bool(not fallback and d_ref and d_ref > 0 and volume and volume > 1.0e3)
    out = {
        "rim_found": True,
        "measurable": measurable,
        "area_km2": area / 1e6 if area else None,
        "equivalent_diameter_km": 2 * math.sqrt(area / math.pi) / 1000 if area else None,
        "partial_rim": "partial_rim" in issues,
    }
    if measurable:
        spill = depth.get("fill_sinks") or {}
        spill_v = number(spill.get("V_to_spill_m3"))
        out.update({
            "depth_m": d_ref,
            "depth_max_min_m": number(depth.get("depth_max_min_m")),
            "volume_km3": volume / 1e9,
            "rim_elevation_m": number((depth.get("rim_reference") or {}).get("z_rim_ref_m")),
            "floor_elevation_m": number((depth.get("floor_reference") or {}).get("z_floor_ref_m")),
            "volume_to_spill_km3": spill_v / 1e9 if spill_v else None,
        })
    elif fallback:
        # kept for the record, never shown as a measurement
        out["fallback_volume_km3"] = volume / 1e9 if volume else None
    return out


def edifice_of(metrics):
    base = metrics["morphometrics"]
    vols = metrics["volumes"]
    return {
        "reliable": "degenerate_base" not in (metrics["meta"].get("run_issues") or []),
        "base_area_km2": (number(base.get("A_base_m2")) or 0) / 1e6,
        "volume_km3": (number(vols.get("V_total_m3")) or 0) / 1e9,
        "height_m": number(metrics["height_model"].get("h_max_m")),
    }


# ---------------------------------------------------------------- detectors
def why_filling_failed(d, shield):
    """One sentence for the reason recorded by the depression-filling detector."""
    code = d.get("fail_reason") or d.get("reject_reason") or ""
    area, depth, vol = number(d.get("area_km2")), number(d.get("depth_max_m")), number(d.get("vol_km3"))
    limits = d.get("thresholds") or {}
    fixed = {
        "seed_not_inside_any_depression": "The GVP location lies in no closed depression.",
        "no_gvp_seed": "It needs the GVP location, and no volcano was given.",
        "seed_out_of_bounds": "The GVP location falls outside the DEM.",
        "no_filled_depression": "The DEM contains no closed depression.",
        "no_component_above_min_size": "The DEM contains no closed depression large enough.",
        "seed_far_from_depression": "The depression found is too far from the GVP location.",
        "chosen_below_min_component_px": "The depression found is smaller than 200 cells.",
        "no_valid_pixels": "The DEM has no valid cells.",
    }
    if code in fixed:
        return code, fixed[code]
    if code == "below_caldera_depression_thresholds" and area is not None:
        return code, (
            f"The depression found is {area:.2f} km², {depth:.0f} m deep and {vol:.3f} km³; "
            f"at least {limits.get('min_area_km2', 10):g} km², {limits.get('min_depth_m', 30):g} m "
            f"and {limits.get('min_vol_km3', 0.1):g} km³ are required.")
    parts = []
    if "depth_too_shallow" in code:
        parts.append(f"it is {depth:.0f} m deep and at least {limits.get('min_depth_m', 50):g} m are required")
    if "solidity_too_low" in code:
        parts.append("its outline is not compact")
    if "area_out_of_range" in code:
        parts.append(f"its area is {area:.2f} km², outside {limits.get('min_area_km2', 0.3):g}–{limits.get('max_area_km2', 60):g} km²")
    if parts:
        return code, "The depression was not accepted: " + "; ".join(parts) + "."
    return code or "not_recorded", "No depression could be outlined."


def step(key, verdict, text, code=""):
    return {"detector": key, "name": NAMES[key], "verdict": verdict, "text": text, "reason_code": code}


def continental_steps(det):
    final = det.get("rim_method") or det.get("method")
    filled = final == "fillsinks_continental_fallback"
    contour = ((det.get("quota_degenerate") or {}).get("elevation_detail") if filled else None) \
        or det.get("elevation_detail") or {}
    level = number(contour.get("level_m"))
    at = f"Drawn at {level:.0f} m. " if level is not None else ""
    if det.get("failed"):
        return ([step("contour", "not_found", "No closed outline was found at this elevation.",
                      det.get("fail_reason", ""))],
                "No rim was found. You can draw it or import it.")

    border = bool(contour.get("selected_touches_border"))
    empty = bool(det.get("quota_closed_ring_without_depression"))
    if not border and not empty:
        return ([step("contour", "accepted", at + "It encloses a depression.")],
                "The rim is this contour.")

    code = "touches_border" if border else "closed_ring_without_depression"
    steps = [step("contour", "rejected",
                  at + ("It reaches the edge of the DEM." if border else "It encloses no measurable depression."), code)]
    if filled:
        d = det.get("fillsinks_detail") or {}
        steps.append(step("filling", "accepted",
                          f"The depression contains the GVP location, is {number(d.get('depth_max_m')) or 0:.0f} m deep "
                          "to its outlet and has a compact outline."))
        return steps, "The rim is the edge of the filled depression."
    code, text = why_filling_failed(det.get("fillsinks_continental_rejected") or {}, shield=False)
    steps.append(step("filling", "rejected", text, code))
    return steps, "Both were rejected, so the app shows the first outline."


def slope_steps(det, slope_is_poor):
    """Shield and island presets. slope_is_poor: the test of the engine for the
    slope-based rim, repeated because the engine does not record it when the
    alternatives give nothing better."""
    final = det.get("rim_method") or det.get("method")
    shield = det.get("preset") == "shield"
    if det.get("failed"):
        steps = [step("slope", "not_found", "No steep wall could be outlined.", det.get("fail_reason", ""))]
        if det.get("fallback_elevation_adaptive"):
            steps.append(step("adaptive", "not_found", "No compact contour was found.",
                              (det["fallback_elevation_adaptive"] or {}).get("fail_reason", "")))
        return steps, "No rim was found. You can draw it or import it."

    if det.get("slope_failed_reason"):
        steps = [step("slope", "not_found", "No steep wall could be outlined.", det["slope_failed_reason"])]
    elif det.get("slope_rim_degenerate") or slope_is_poor:
        steps = [step("slope", "rejected", "The outline is small and ragged.", "degenerate_slope_rim")]
    else:
        text = "It follows the steepest walls near the summit."
        if det.get("partial"):
            text = "Only a small part of the wall was found: low confidence."
        return [step("slope", "accepted", text, det.get("partial_reason", ""))], "The rim is the edge of these walls."

    if final == "fillsinks_fallback":
        d = det.get("fillsinks_detail") or {}
        steps.append(step("filling", "accepted",
                          f"The depression is {number(d.get('area_km2')) or 0:.1f} km² and "
                          f"{number(d.get('depth_max_m')) or 0:.0f} m deep to its outlet."))
        return steps, "The rim is the edge of the filled depression."
    if det.get("fillsinks_rejected"):
        code, text = why_filling_failed(det["fillsinks_rejected"], shield)
        steps.append(step("filling", "rejected", text, code))
    if final == "elevation_contour_adaptive_fallback":
        d = det.get("elevation_adaptive_detail") or {}
        ratio = number(d.get("selected_ratio"))
        level = f"Compact contour at {ratio:.2f} of the highest elevation." if ratio else "A compact contour was found."
        steps.append(step("adaptive", "accepted", level))
        return steps, "The rim is this contour."
    steps.append(step("filling", "rejected", "It gave no acceptable depression.", "not_recorded"))
    steps.append(step("adaptive", "rejected", "It gave no better outline.", "not_recorded"))
    return steps, "All were rejected, so the app shows the first outline."


def detection_of(auto_metrics, auto_ring, dem):
    meta = auto_metrics["meta"]
    det = meta.get("caldera_rim_detection") or {}
    preset = meta.get("preset_selection") or {}
    name = str(det.get("preset") or preset.get("rim_preset") or "")
    if name == "continental" or "elevation_detail" in det:
        steps, outcome = continental_steps(det)
    else:
        steps, outcome = slope_steps(det, slope_rim_is_poor(det, auto_ring, dem))
    return {"preset": name, "from_gvp_type": preset.get("preset_source") == "gvp_mapping",
            "steps": steps, "outcome": outcome}


def slope_rim_is_poor(det, ring, dem):
    roi = number(det.get("roi_px"))
    if det.get("preset") != "shield" or not roi or ring is None:
        return False
    from skimage.draw import polygon
    from skimage.morphology import convex_hull_image
    rows, cols = polygon(ring[:, 1] - 0.5, ring[:, 0] - 0.5, dem.shape)
    mask = np.zeros(dem.shape, dtype=bool)
    mask[rows, cols] = True
    n = float(mask.sum())
    return bool(n and n / float(convex_hull_image(mask).sum()) < 0.75 and n / roi < 0.05)


# ---------------------------------------------------------------- rims
def ring_on_grid(feature, src):
    """Outer ring as (column, row) on the DEM grid, cell corners at integers."""
    if not feature:
        return None
    ring = np.asarray(feature["geometry"]["coordinates"][0], dtype=float)
    xs, ys = warp_transform("EPSG:4326", src.crs, ring[:, 0].tolist(), ring[:, 1].tolist())
    inv = ~src.transform
    return np.array([inv * (x, y) for x, y in zip(xs, ys)])


def user_rim(feature):
    p = (feature or {}).get("properties") or {}
    points = max(0, len(feature["geometry"]["coordinates"][0]) - 1)
    if p.get("import_method") == "geojson_file":
        origin, text = "imported", f"Imported from {p.get('import_file_name') or 'a GeoJSON file'}"
    else:
        origin, text = {
            "vertex_edit": ("moved", "Earlier rim of the user, with points moved by hand"
                            if p.get("started_from") == "user" else "Automatic rim with points moved by hand"),
            "manual_vertex_draw": ("drawn", "Drawn point by point"),
            "manual_freehand": ("freehand", "Traced freehand"),
        }.get(p.get("rim_edit_method"), ("supplied", "Supplied by the user"))
    return {"origin": origin, "text": text, "points": points, "saved_at": p.get("saved_at")}


# ---------------------------------------------------------------- section
def crossings(ring, row):
    """Columns at which a ring crosses a horizontal line of the grid."""
    out = []
    for (x0, y0), (x1, y1) in zip(ring[:-1], ring[1:]):
        # one end counts as above when it lies exactly on the line, so that a
        # vertex on it is crossed once
        if (y0 <= row) != (y1 <= row):
            out.append(x0 + (row - y0) * (x1 - x0) / (y1 - y0))
    return sorted(out)


def centroid(ring):
    x, y = ring[:, 0], ring[:, 1]
    cross = x[:-1] * y[1:] - x[1:] * y[:-1]
    area = cross.sum() / 2
    if abs(area) < 1e-9:
        return float(x.mean()), float(y.mean())
    return (float(((x[:-1] + x[1:]) * cross).sum() / (6 * area)),
            float(((y[:-1] + y[1:]) * cross).sum() / (6 * area)))


def section_of(dem, src, current, auto, res):
    """Elevations along the grid row through the centroid of the rim in use."""
    ring = current if current is not None else auto
    if ring is None:
        return None
    h, w = dem.shape
    row = int(np.clip(math.floor(centroid(ring)[1]), 0, h - 1))
    line = row + 0.5
    cur_x = crossings(ring, line)
    auto_x = crossings(auto, line) if auto is not None else []
    if len(cur_x) < 2:
        return None
    lo, hi = min(cur_x + auto_x), max(cur_x + auto_x)
    pad = max(5.0, 0.3 * (hi - lo))
    c0, c1 = max(0, int(lo - pad)), min(w, int(math.ceil(hi + pad)))
    z = dem[row, c0:c1]
    ends_x = [src.transform * (c0, line), src.transform * (c1, line)]
    lon, lat = warp_transform(src.crs, "EPSG:4326", [p[0] for p in ends_x], [p[1] for p in ends_x])
    return {
        "distance_m": [round((i + 0.5) * res, 1) for i in range(len(z))],
        "elevation_m": [round(float(v), 1) if np.isfinite(v) and v > -9000 else None for v in z],
        "rim_m": [round((c - c0) * res, 1) for c in cur_x],
        "automatic_rim_m": [round((c - c0) * res, 1) for c in auto_x],
        "ends_lonlat": [[lon[0], lat[0]], [lon[1], lat[1]]],
    }


# ---------------------------------------------------------------- summary
def build(run_dir):
    run_dir = Path(run_dir)
    metrics_path = find_metrics(run_dir)
    metrics = read_json(metrics_path) if metrics_path else None
    if metrics is None:
        raise FileNotFoundError("This run has no results yet.")
    meta = metrics["meta"]
    info = read_json(run_dir / "meta.json") or {}
    measured_on_user_rim = meta.get("rim_source") == "edited"
    auto_metrics = read_json(run_dir / "auto_result.json") if measured_on_user_rim else metrics

    edited_path = run_dir / "caldera_rim_edited.geojson"
    auto_feature = read_json(run_dir / "caldera_rim_auto.geojson")
    edited = read_json(edited_path)

    with rasterio.open(run_dir / "dem_working.tif") as src:
        dem = src.read(1).astype(float)
        res = abs(src.transform.a)
        auto_ring = ring_on_grid(auto_feature, src)
        user_ring = ring_on_grid(edited, src)
        current_ring = user_ring if measured_on_user_rim and user_ring is not None else auto_ring
        section = section_of(dem, src, current_ring, auto_ring, res)
        crs = src.crs
        dem_info = {"file": info.get("original_file_name") or meta.get("original_file_name"),
                    "rows": dem.shape[0], "columns": dem.shape[1], "cell_m": round(res, 2),
                    "crs": f"EPSG:{crs.to_epsg()}" if crs and crs.to_epsg() else "custom",
                    "crs_name": crs.to_dict(projjson=True).get("name") if crs else None}

    vnum = str(info.get("vnum") or "").strip()
    rec = gvp_record(vnum) if vnum else None
    # a rim saved, or removed, after the last measurement
    newer = edited is not None and edited_path.stat().st_mtime > metrics_path.stat().st_mtime
    return {
        "schema": SCHEMA,
        "process_id": run_dir.name,
        "measured_at": meta.get("timestamp_utc"),
        "volcano": {
            "name": rec["name"] if rec else None,
            "gvp_number": rec["vnum"] if rec else None,
            "type": rec["primary_volcano_type"] if rec else None,
            "region": rec.get("region") if rec else None,
            "location_lonlat": [rec["longitude"], rec["latitude"]] if rec else None,
        },
        "gvp_number_unknown": vnum if vnum and not rec else None,
        "dem": dem_info,
        "detection": detection_of(auto_metrics, auto_ring, dem) if auto_metrics else None,
        "automatic": values_of(auto_metrics) if auto_metrics else None,
        "current": {
            "source": "user" if measured_on_user_rim else "automatic",
            "rim": user_rim(edited) if measured_on_user_rim and edited else None,
            "values": values_of(metrics),
        },
        "needs_measuring": bool(newer or (edited is not None) != measured_on_user_rim),
        "edifice": edifice_of(metrics),
        "section": section,
    }


def main():
    if len(sys.argv) != 2:
        print("usage: run_summary.py <run folder>", file=sys.stderr)
        return 2
    try:
        summary = build(sys.argv[1])
    except FileNotFoundError as e:
        print(str(e), file=sys.stderr)
        return 3
    text = json.dumps(summary, ensure_ascii=False, allow_nan=False)
    sys.stdout.buffer.write(text.encode("utf-8") + b"\n")
    return 0


if __name__ == "__main__":
    os.environ.setdefault("MPLBACKEND", "Agg")
    raise SystemExit(main())
