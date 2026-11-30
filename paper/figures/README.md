# Figures of the MorphoVolc 2.0 paper

Scripts that produce Figures 1–6 of the MorphoVolc 2.0 manuscript (JVGR) from the
outputs of the frozen release v0.5.2.

| File | Content |
|---|---|
| `figures.yaml` | paths, run folders, cases, colours, dpi, sizes, and the tabulated values used by Figs 5–6 |
| `style.py` | graphic style: Okabe–Ito palette, fonts, scale bar, panel labels, saving |
| `common.py` | data helpers: configuration, DEM reading, hillshade, rim projection with the frozen engine |
| `layout.py` | automatic placement of labels (with leader lines), legends, scale bars and panel letters; geometric layout check |
| `fig1_workflow.py` | Fig. 1, workflow with the continental and shield presets |
| `fig2_definitions.py` | Fig. 2, depth and volume definitions (schematic) |
| `fig3_detectors.py` | Fig. 3, what each detector sees (Darwin, Fentale, Puyehue) |
| `fig4_cases.py` | Fig. 4, six representative cases and location map |
| `fig5_literature.py` | Fig. 5, measured versus published diameter and depth |
| `fig6_sensitivity.py` | Fig. 6, sensitivity of the volume to the rim position (Long Valley) |
| `figS_sheets.py` | Figs. S1–S24, per-volcano sheets of the Supplementary material (Section S2). The edifice base is recomputed with the frozen engine and cached in `out/_cache/`: the first run takes about 25 minutes, later runs about 2 s per sheet. Select sheets with `SHEETS=4,12`. |
| `make_figures.py` | builds all figures, or a subset with `--only` |
| `data/coastlines_gshhs_l.npz` | low-resolution coastlines for the location map |

## Requirements

Python 3.11 with the versions of `backend/requirements-v0.5.2-frozen.txt`
(NumPy 2.4.6, SciPy 1.17.1, scikit-image 0.26.0, rasterio 1.4.4, pyproj 3.7.2,
Matplotlib 3.11.2, PyYAML 6.0.4). The scripts import the frozen engine
`backend/scripts/volume_unified.py` for rim projection, masks and the reference ring.

## Input data

The run outputs listed under `runs:` in `figures.yaml` (each folder holds
`dem_working.tif`, `caldera_rim_auto.geojson` and `metrics_*.json`):
the non-regression runs of 26 November 2026 (`_nonreg_vu/<DEM>/new`), the Fernandina
GLO-30 run `1b6178e5`, and the imported-rim runs of Ambrym (`ddb0929d`) and Valles (`e6a33803`).
Criterion-based and published rims are read from `benchmark/rims/`.

## Run

```bash
python paper/figures/make_figures.py --data-dir backend/outputs
python paper/figures/make_figures.py --data-dir backend/outputs --only fig4_cases
```

Figures are written to `paper/figures/out/` as PNG (300 dpi) and PDF. Each script
prints the checks it makes against the run metrics (e.g. the slope threshold of
Darwin, the rim areas of Fig. 4, the reference-ring elevation of Long Valley).

## Layout check

After drawing, `layout.check_figure` computes the display boxes of every text and legend and
reports overlaps with other texts, symbols, data lines (clipped to their panel), panel borders,
legends and leader lines, plus scale bars touching a rim. `make_figures.py` prints the report and
exits with status 1 if any conflict remains: figures are delivered only with zero conflicts.
Labels are placed by a deterministic search around each symbol; a label without a leader line
must be closer to its own symbol than to any other.

## Notes

- Fig. 6c: `displacement_method: given` uses the values computed by M.S. on the working
  DEM; `cityblock` or `euclidean` recompute them here (differences of a few metres).
- The coastlines are the low-resolution GSHHG shorelines as packaged in `basemap-data`;
  check their licence before redistribution.
