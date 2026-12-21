# Acceptance test — GeoJSON rim import (release v0.5.3)

The rim editor (`RimMapModal.js`) has an **Import GeoJSON** button. The file must hold one Polygon in lon/lat (EPSG:4326, `[lon, lat]`), the format the editor writes and `volume_unified.py` reads; the files in `benchmark/rims/` are in this format. The polygon is saved unchanged as `caldera_rim_edited.geojson` of the run (provenance in `properties.import_method`, `import_file_name`, `imported_at`), then **Recalculate** updates the results. The engine is that of v0.5.2 (commit 23e45d9), unchanged.

Checks before saving: one Feature (or a FeatureCollection with one Feature); Polygon with a single closed ring; lon/lat coordinates; all vertices inside the DEM extent of the run (lon/lat envelope from `dem_preview.json`); confirmation before replacing an existing edited rim.
Known limit: the envelope is larger than the area with valid data (corner wedges of the UTM reprojection), so a polygon lying entirely in a corner wedge is not detected.

## A. Benchmark rims (import + Recalculate)
Import each file of `benchmark/rims/` into a run of its DEM (GVP number entered), press Recalculate, then:

    python3 benchmark/import_test_v0.5.3/check_import.py --repo . --outputs backend/outputs \
        Fogo_rim=<processId> Karthala_rim=<processId> ...

Level 1: saved polygon identical to the source file, coordinate by coordinate, with import provenance. Level 2: area, depth p90/p05, depth max/min and Vc equal to the final benchmark table within the rounding of the published value.

## B. Files that must be rejected (`must_reject/`)
Import each into the Karthala run: an explicit message appears and the run's `caldera_rim_edited.geojson` is unchanged (compare `sha256sum` before/after).

| File | Expected rejection |
|---|---|
| 01_multipolygon | MultiPolygon |
| 02_two_features | FeatureCollection with 2 features |
| 03_polygon_with_hole | polygon with a hole |
| 04_open_ring | ring not closed |
| 05_utm38s_with_crs | declared CRS not EPSG:4326 |
| 06_utm38s_no_crs | coordinates not in degrees |
| 07_lat_lon_swapped | outside the DEM extent |
| 08_not_json | not JSON |
| 09_bare_geometry | geometry without Feature |
| 10_Fogo_rim_for_Karthala_run | outside the DEM extent |
| 11_karthala_partly_outside | 36 of 59 vertices outside the DEM extent |

## C. Overwrite
Import into a run that already has an edited rim: a confirmation is requested; on Cancel the file is unchanged.

## D. Editor unchanged
Draw new rim + Save, Edit rim + Save, Freehand rim + Save and Reset to auto behave as before.
