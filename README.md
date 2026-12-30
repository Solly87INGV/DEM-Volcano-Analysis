# MorphoVolc 2.0

MorphoVolc measures the **area, depth and volume of a caldera or summit crater** on a digital elevation model (DEM). It proposes a rim, shows it on the relief and tells why it chose it; the user keeps the rim or corrects it, and the measurement is repeated with the same definitions.

It runs in the browser, on your own computer, from a single Docker container.

![MorphoVolc 2.0: the rim corrected by the user, with the values before and after](docs/images/compare.png)

**This version: v0.6.0.** It brings the new interface and the new PDF report. The detection and measurement engine (`backend/scripts/volume_unified.py`) detects and measures as in v0.5.2 (commit `23e45d9`). Two things changed in it: the drawing of the relief and of the figures, and the reading of a rim drawn or imported by the user, which up to v0.5.3 was measured half a cell to the south-east (see `benchmark/rims/README.md`).

---

## Quick start

```bash
git clone --branch v0.6.0 https://github.com/Solly87INGV/DEM-Volcano-Analysis.git
cd DEM-Volcano-Analysis
docker compose up -d --build
```

Open `http://localhost:5000`. Uploaded DEMs and results are kept in `backend/uploads/` and `backend/outputs/`. After changing the code, run the last command again.

## How to use it

1. **Choose the DEM and the volcano.** The DEM is a GeoTIFF with a coordinate system; as a guide, a tile about twice as wide as the caldera and centred on it. Search the volcano by name or by its number in the Global Volcanism Program (GVP) list. The number is optional but strongly recommended: the volcano type selects the detectors, the location tells them where to look.
2. **Check the rim.** The left panel lists the detectors that were tried, with what was accepted or rejected and why. A warning appears when the rim does not enclose a measurable depression.
3. **Correct it if needed.** *Move the points*, *Draw point by point*, *Trace freehand* or *Import a GeoJSON file*, then *Save and measure again*. The automatic rim is kept: the values are shown before and after, and *Restore the automatic rim* brings it back.
4. **Take the results.** PDF report, values (CSV), run record (JSON) and rim (GeoJSON).

An imported rim is one Polygon with a single closed ring, in longitude and latitude (EPSG:4326), inside the extent of the DEM. Its coordinates are used unchanged, and the rim is measured where they are.

The address of a run, `http://localhost:5000/?run=<number>`, opens it again later.

---

## What it does

**Three rim detectors**, tried in an order that depends on the GVP type and on tests read from the DEM:

| Detector | How it works | Used for |
|---|---|---|
| Slope-based | the steepest cells near the summit, joined into one region | shields, small cones, domes and maars |
| Elevation contour | the contour at 80% of the highest elevation, closest to the GVP location; an adaptive version (80–96%) is the last resort on shields | stratovolcanoes, calderas and all other types |
| Depression filling | the filled depression that contains the GVP location, if it passes tests on depth, area and shape | when the first detector is not enough |

**One set of definitions**, for every rim, automatic or supplied by the user:

| Value | Definition |
|---|---|
| Rim elevation | 90th percentile of the elevations in a ring three cells wide, just outside the rim |
| Floor elevation | 5th percentile of the elevations inside the rim |
| Depth | rim elevation minus floor elevation |
| Maximum depth | highest cell of the ring minus lowest cell inside the rim |
| Caldera volume | space between the ground and the horizontal plane at the rim elevation, inside the rim |
| Volume to the outlet | volume of the filled depression up to its lowest outlet, when available |

The app also gives a first-order estimate of the whole volcano (base area, height, volume as a truncated cone), when a closed base is found in the DEM.

**The method is deterministic**: in the same software environment, the same DEM, volcano number and rim give the same values. There is no trained or random component.

## Limits

- The rim is an interpretation and weighs on the volume more than on the area. Only the user can tell whether it is the right one.
- The volume is the present cavity. It is not a collapse or erupted volume, and it leaves out what fills the caldera.
- Rules and thresholds were developed on 23 volcanoes, on grids of 20–31 m. Automatic detection is untested on other volcanoes and resolutions.
- Open calderas, calderas filled by cones or domes and small craters often have no valid automatic rim: the user supplies it.
- Uploaded DEMs are saved in `backend/uploads/` under their own name. Do not upload a file taken from that folder: it would be overwritten while it is being read. Keep reference DEMs in a subfolder, e.g. `backend/uploads/benchmark/`.
- The extent check of an imported rim uses the longitude and latitude limits of the DEM, slightly larger than the area with valid data.

---

## Benchmark

`benchmark/rims/` holds the reference rims of the benchmark calderas that are not closed automatically, with the scripts that regenerate them; its README lists the DEM and the volcano number of each case. `benchmark/regression/run.sh` checks that a new version gives the same values as an earlier one. The DEMs (Copernicus GLO-30, from OpenTopography) are not included.

## Reproducing the published values

The benchmark was computed in the Docker container of v0.5.2: Node 20, Python 3.11.2, and the packages listed in `backend/requirements-v0.5.2-frozen.txt`. The Dockerfile installs `backend/requirements.txt` (minimum versions), so a new image may contain newer libraries; for the exact environment install the frozen list instead.

---

## Repository

- `frontend/`: interface (React, Leaflet)
- `backend/server.js`: server (Node/Express)
- `backend/scripts/`
  - `complete_dem_analysis.py`: step 1, DEM reprojected to the local UTM zone and terrain maps
  - `volume_unified.py`: step 2, base, rim, depth and volume
  - `run_summary.py`: what the interface shows about a run
  - `build_pdf_report.py`: PDF report
  - `legacy/`: scripts of version 1, not used
- `backend/data/gvp_holocene.json`: frozen copy of the GVP list (Volcanoes of the World 5.3.6)
- `benchmark/`, `paper/figures/`, `docs/`: reference rims, scripts of the figures, design notes

## Files of a run

In `backend/outputs/<processId>/`:

| File | Content |
|---|---|
| `meta.json` | name of the DEM, volcano number and type |
| `dem_working.tif` | DEM in metres used for the measurement |
| `metrics_<DEM>.json`, `.csv` | all values, detector used, tests and their outcome |
| `auto_result.json` | values of the automatic rim, kept when the user corrects it |
| `caldera_rim_auto.geojson`, `caldera_rim_edited.geojson` | automatic rim and rim of the user |
| `dem_preview.png`, `.json` | relief shown in the map |
| `double_*.png`, `final_doublet_*.png` | terrain maps |
| `report.pdf` | last report opened |

## API

| Request | What it does |
|---|---|
| `POST /process` | step 1; form fields `demFile`, `originalFileName`, `vnum` (GVP number); returns `processId` |
| `GET /processStatus/<id>` | `processing`, `completed` or `failed` with the reason; `measuring` while step 2 runs |
| `POST /calculateVolume` | step 2; form field `processId`; uses the rim of the user if there is one |
| `GET /api/summary/<id>` | values, detectors tried, automatic and current rim |
| `GET`, `POST`, `DELETE /api/rim/<id>` | read, save or remove the rim of the user (GeoJSON, longitude and latitude) |
| `GET /api/metrics/<id>?format=json\|csv` | file with all the values |
| `GET /api/report/<id>` | PDF report, built at each request |
| `GET /api/gvp/search?q=<text>`, `GET /api/gvp/<number>` | GVP list |
| `GET /health` | state of the server |

## Development without Docker

```bash
cd backend && pip install -r requirements.txt && npm install && npm start     # http://localhost:5000
cd frontend && npm install && npm start                                       # http://localhost:3000
```

The server reads `PORT`, `PYTHON_BIN`, `UPLOADS_DIR`, `OUTPUTS_DIR` and `FRONTEND_BUILD_DIR` from the environment or from `.env`. On a machine without a display set `MPLBACKEND=Agg` and `QT_QPA_PLATFORM=offscreen`. Values to compare with the published ones should come from the container.

---

## How to cite

Give the article and the version that you used, e.g. *MorphoVolc 2.0, version 0.6.0*:

> Solinas, M., Gentili, C., Musacchio, M., Silvestri, M., Buongiorno, M.F., Falcone, S., 2026. MorphoVolc: an open-source workflow for DEM-based morphometry and volume estimation of volcanic edifices. Applied Computing and Geosciences 31, 100399. https://doi.org/10.1016/j.acags.2026.100399

The article describes the first version, whose code is release [v0.1.1](https://github.com/Solly87INGV/DEM-Volcano-Analysis/releases/tag/v0.1.1). Version 2.0 finds the rim and measures depth and volume in a different way, summarized above.

## License

MIT, see `LICENSE`. The Barlow fonts in `backend/assets/fonts/` are under the SIL Open Font License.
