# Non-automatic reference caldera rims — MorphoVolc 2.0 benchmark (v0.5.2)

Eleven rims come from an explicit criterion or a published map; the rim of Karthala was traced by the operator (see the table).

Polygons in lon/lat (EPSG:4326, GeoJSON Feature Polygon, `properties.source = "edited"`; `properties.origin`, where present, describes the criterion).

**Reproducing the published values:** process the DEM with the listed GVP volcano number, import the file with
**Import a GeoJSON file** among the tools to correct the rim, then press **Save and measure again** (from v0.6.0; in v0.5.3 the
buttons are **Import GeoJSON** and **Recalculate**). The import procedure is verified in `benchmark/import_test_v0.5.3/`.

| File | Volcano (GVP no.) | DEM | Rim criterion | Reference run |
|---|---|---|---|---|
| Ambrym_outer_rim.geojson | Ambrym (257040) | Ambrym_1.tif | convex hull of the caldera floor (slope < 5°, Gaussian σ = 2 px) | ddb0929d |
| Fogo_rim.geojson | Fogo (384010) | Fogo_recenter.tif | radial crest of the Pico do Fogo summit crater (36 rays) | 1b2bf4d0 |
| Aniakchak_rim.geojson | Aniakchak (312090) | Aniakchak.tif | radial crest (10° step), straight closure across The Gates | 517da9fb |
| Valles_rim.geojson | Valles (327010) | Valles.tif | drainage divide of the caldera catchment (D8) above the single outlet (San Diego Canyon) | e6a33803 |
| Nyamulagira_rim.geojson | Nyamulagira (223020) | Nyamulagira.tif | radial crest (36 rays, 0.6–1.6 km from the centre) | d8fb64d2 |
| Long_Valley_rim.geojson | Long Valley (323822) | Long_Valley.tif | published rim: Bailey (1989), USGS I-1933 / DDS-81, `caldera` layer (NAD27 → WGS84) | bbea0937* |
| Chaiten_rim.geojson | Chaitén (358041) | Chaiten.tif | wall foot at the outer edge of the moat (+60 m above the moat floor), gaps closed with straight segments | 0f727d24* |
| Izu-Oshima_rim.geojson | Izu-Oshima (284010) | Izu-Oshima_2.tif | caldera wall crest (slope > 22°), open E side closed with a straight segment | a49db9a8* |
| Piton_Dolomieu_rim.geojson | Piton de la Fournaise (233020) | Piton_de_la_fournaise.tif | top of the Dolomieu crater wall (slope < 10° after the > 25° wall) | 0bc36b3b* |
| Pagan_rim.geojson | Pagan (284170) | Pagan.tif (14 km tile) | radial crest of the summit crater (first peak with 3 m prominence); diameter only, floor is GLO-30 void-fill | 4b73b9fe* |
| Tengger_rim.geojson | Tengger (263310) | Tengger.tif (20 km tile) | crest of the Sea of Sand caldera wall (slope > 28°), W side closed with a straight segment | 1c4819d2* |
| Karthala_rim.geojson | Karthala (233010) | Karthala.tif | **traced by the operator** (M.S.) in the rim editor along the crest of the outermost caldera wall, the structure chosen with F.G. for this composite caldera; checked against `scripts/karthala_outer_wall_check.py` (outer-wall criterion, not the reference) | 01624dc3 |

\* Run folder no longer on disk; values are recorded in the benchmark table and are reproducible from this file and the DEM.

DEMs: Copernicus GLO-30 (via OpenTopography), reprojected to UTM by MorphoVolc step 1.
Apart from Karthala, hand-drawn rims were used only to quantify the sensitivity of the volume to the rim position; they are not reference rims.

`scripts/` contains one script per criterion that regenerates these rims from the DEMs (all within one DEM pixel of the archived files); see `scripts/README.md`.

## Pixel convention of the GeoJSON files (known issue of release v0.5.2)

`volume_unified.py` v0.5.2 writes automatic rims (`caldera_rim_auto.geojson`, via `write_auto_rim_geojson` → `_pixel_to_map_xy`) with their vertices at pixel centres (column + 0.5, row + 0.5), whereas its loader (`load_edited_rim_contour_from_geojson`) converts coordinates with the inverse transform alone, i.e. as pixel corners. The two differ by half a pixel (10–15 m on the benchmark grids).

- **The files in this folder are archived unchanged, because they reproduce the published values.** The scripts write them at pixel corners (`rasterio.transform.xy(..., offset="ul")`), so the loader reads each vertex exactly where the criterion found it. In a GIS, the criterion-based rims therefore appear shifted by half a pixel to the north-west of the pixels selected by the criterion.
- **Karthala** (operator-traced rim) is the file saved by the rim editor (`manual_vertex_draw`): its vertices are where the operator placed them, and importing it reproduces the values of run 01624dc3 exactly.
- **Long Valley** (published rim, true geographic coordinates) is read half a pixel to the south-east; the effect on its values is negligible (*V*c −0.06%, *d*max/min −0.2%).
- **Automatic rims re-imported** from their `caldera_rim_auto.geojson` are measured half a pixel to the south-east of the contour used in the run, and their depths can differ from the metrics by a few percent (e.g. Fentale, *d*max/min 342 m instead of 357 m). The values of the automatic cases come from the runs, not from re-imported files.
- The paper figures (`paper/figures/common.py`) shift automatic rims back by half a pixel, so that the drawn rim is the measured contour.

The engine is frozen; the fix (one convention for export and import) is planned for the next release, after a what-if analysis and a non-regression test on the 23 DEMs.
