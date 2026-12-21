#!/usr/bin/env python3
"""Acceptance test of the GeoJSON rim import (release v0.5.3).

For each rim imported from benchmark/rims/ through the rim editor (Import GeoJSON)
and recalculated, checks:
  level 1 - the polygon saved in outputs/<run>/caldera_rim_edited.geojson is
            identical, coordinate by coordinate, to the source file, and carries
            the import provenance (properties.import_method / import_file_name);
  level 2 - area, depth p90/p05, depth max/min and caldera volume in the run's
            metrics match the final benchmark table, within the rounding of the
            published value (half a unit of its last digit).

Usage (standard library only):
  python3 check_import.py --repo <repo root> --outputs <backend/outputs> \
      Fogo_rim=<processId> Karthala_rim=<processId> ...
"""
import argparse
import glob
import json
import sys
from decimal import Decimal
from pathlib import Path

# Final benchmark table (claude/tabella_finale_benchmark.csv, v0.5.2), as published:
# area km2, depth p90/p05 m, depth max/min m, Vc km3. None = not reported.
REFERENCE = {
    "Ambrym_outer_rim":   ("114.9989", "204.9", "445.3", "11.684"),
    "Fogo_rim":           ("0.19445", "121.4", "163.6", "0.00972"),
    "Aniakchak_rim":      ("79.8504", "799.4", "924.4", "47.005"),
    "Valles_rim":         ("446.3528", "712.2", "1254.6", "193.359"),
    "Long_Valley_rim":    ("443.7", "566", "1136", "175"),
    "Chaiten_rim":        ("5.69", "181", "329", "0.363"),
    "Izu-Oshima_rim":     ("7.11", "164", "267", "0.566"),
    "Piton_Dolomieu_rim": ("0.9", "348", "394", "0.183"),
    "Nyamulagira_rim":    ("3.4965", "167.2", "193.6", "0.3"),
    "Pagan_rim":          ("0.197", None, None, None),  # diameter only: floor is GLO-30 void-fill
    "Tengger_rim":        ("44.9", "467", "564", "15.4"),
    "Karthala_rim":       ("6.6877", "234.8", "313.9", "0.512"),
}
LABELS = ("A_km2", "d_p90p05_m", "d_maxmin_m", "Vc_km3")


def half_unit(s):
    exp = Decimal(s).as_tuple().exponent
    return float(Decimal(5) * Decimal(10) ** (exp - 1))


def measured(metrics):
    cd = metrics["volume_model"]["inputs_used"]["caldera_depth"]
    return (
        metrics["morphometrics"]["A_caldera_m2"] / 1e6,
        cd.get("depth_ref_m"),
        cd.get("depth_max_min_m"),
        metrics["volumes"]["V_caldera_m3"] / 1e9,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--outputs", required=True)
    ap.add_argument("pairs", nargs="+", help="<rim name>=<processId>")
    a = ap.parse_args()

    failures = 0
    for pair in a.pairs:
        name, pid = pair.split("=", 1)
        src = json.loads((Path(a.repo) / "benchmark" / "rims" / f"{name}.geojson").read_text())
        run = Path(a.outputs) / pid
        saved = json.loads((run / "caldera_rim_edited.geojson").read_text())
        props = saved.get("properties", {})

        geom_ok = saved["geometry"]["coordinates"] == src["geometry"]["coordinates"]
        prov_ok = (props.get("import_method") == "geojson_file"
                   and props.get("import_file_name") == f"{name}.geojson")

        metrics_files = sorted(glob.glob(str(run / "metrics_*.json")))
        if not metrics_files:
            print(f"{name:20s} {pid}: no metrics_*.json (Recalculate not run?)")
            failures += 1
            continue
        m = json.loads(Path(metrics_files[0]).read_text())
        rim_ok = m["meta"].get("rim_source") == "edited"

        vals = measured(m)
        rows = []
        num_ok = True
        for label, ref, val in zip(LABELS, REFERENCE[name], vals):
            shown = "None" if val is None else f"{val:.6g}"
            if ref is None:
                rows.append(f"{label}={shown} (not in table)")
                continue
            ok = val is not None and abs(val - float(ref)) <= half_unit(ref) + 1e-12
            num_ok &= ok
            rows.append(f"{label}={shown} vs {ref} {'ok' if ok else 'DIFF'}")

        ok = geom_ok and prov_ok and rim_ok and num_ok
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'} {name:20s} {pid}  geometry_identical={geom_ok} "
              f"provenance={prov_ok} rim_source_edited={rim_ok}")
        print("      " + " | ".join(rows))

    print("ALL PASSED" if failures == 0 else f"FAILURES: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
