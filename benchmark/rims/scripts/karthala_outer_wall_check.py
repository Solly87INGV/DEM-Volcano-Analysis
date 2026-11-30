"""Karthala (GVP 233010) - CHECK of the operator-traced reference rim (Karthala_rim.geojson).
The reference rim of Karthala was traced by the operator in the rim editor along the crest of
the outermost caldera wall; this script is not the reference, it is the independent check
reported in Supplementary S3.
Criterion (outer wall, from outside inward): 36 rays every 10 deg from the caldera centre; each
ray is read from 2.0 km inward to 0.3 km, and the rim vertex is the first local maximum followed
by a drop of at least 40 m toward the centre (the first caldera wall met coming from the flank).
Rays with no such wall are dropped and the gap is closed by a straight segment.
DEM: Karthala.tif (GLO-30, ~30.5 m after reprojection)."""
import numpy as np
from rimlib import cli, load_dem, ray, sample, write_geojson, report

CENTRE = (150, 175)                       # centroid of the automatic rim (operator choice)
R_IN_M, R_OUT_M, DROP_M, AZ_STEP, STEP_PX = 300, 2000, 40.0, 10, 0.25


def main():
    args = cli(__doc__).parse_args()
    d, meta = load_dem(args.dem)
    r = np.arange(R_OUT_M / meta["res"], R_IN_M / meta["res"], -STEP_PX)    # outside -> inside
    pts, gaps = [], []
    for az in range(0, 360, AZ_STEP):
        rows, cols = ray(CENTRE, az, r)
        prof = sample(d, rows, cols)
        top, k_top, found = -np.inf, None, None
        for k, v in enumerate(prof):
            if v > top:
                top, k_top = v, k
            elif v < top - DROP_M:
                found = k_top
                break
        if found is None:
            gaps.append(az)
            continue
        pts.append((rows[found], cols[found]))
    rc = np.array(pts)
    write_geojson(rc, meta, args.out,
                  f"Karthala outer-wall check: centre r{CENTRE[0]} c{CENTRE[1]}, 36 rays/10 deg from {R_OUT_M} m "
                  f"inward, first crest followed by a {DROP_M:.0f} m drop; rays without a wall {gaps}")
    print("rays without an outer wall (dropped):", gaps)
    report("Karthala outer-wall check", rc, d, meta, args)


if __name__ == "__main__":
    main()
