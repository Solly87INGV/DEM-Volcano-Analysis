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
Apart from Karthala, no reference rim was traced by hand. The sensitivity of the volume to the rim position is measured by simulation, in `benchmark/sensitivity/`.

`scripts/` contains one script per criterion that regenerates these rims from the DEMs (all within one DEM pixel of the archived files); see `scripts/README.md`.

## Pixel convention of the GeoJSON files

**From v0.6.0 a rim is measured where its coordinates are.** Automatic rims, rims drawn in the app and rims from a GIS all follow this rule, and an automatic rim that is exported and imported again gives the values of its run (rims of more than 2000 points are thinned on export, with an effect below 0.005% at Okmok).

Up to v0.5.3 this was not the case: automatic rims were written correctly, but a rim read from a file (drawn or imported) was measured half a cell to the south-east (10–15 m on the benchmark grids). The fix concerns only the reading (`load_edited_rim_contour_from_geojson`); detection, automatic rims and formulas are unchanged.

**The files in this folder reproduce the published values, computed with v0.5.2.** Their geometry has not been touched. They carry the property `"pixel_convention": "corner"`, which makes v0.6.0 read them as v0.5.2 did; earlier versions ignore it. In practice:

- **Criterion-based rims** were written by the scripts at pixel corners (`rasterio.transform.xy(..., offset="ul")`), for the old reading: each vertex is measured exactly where the criterion found it. In a GIS they appear half a cell to the north-west.
- **Karthala** (traced by the operator) and **Long Valley** (published map) are in true coordinates. With the property they reproduce the published values; without it they are measured where they are drawn. the volume changes by +0.50% at Karthala and by −0.06% at Long Valley (`benchmark/regression/`).

Do not copy the property to other files.
