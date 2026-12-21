# DEM-Volcano-Analysis (MorphoVolc 2.0)

MorphoVolc is an open-source, web-native platform for volcanic edifice morphometry and volumetric estimation from Digital Elevation Models (DEMs). Version 2.0 measures the volcanic edifice and its summit caldera or crater: base contour, caldera rim, rim-to-floor depth and caldera volume, with the detection method chosen from the volcano type of the Smithsonian Global Volcanism Program (GVP).

The system is composed of:
- **Frontend**: React web UI (upload, progress tracking, results, rim editor, export)
- **Backend**: Node/Express orchestration service (REST API, file upload, process management)
- **Python pipeline** (headless), in two steps:
  1. `complete_dem_analysis.py` — DEM standardisation (geographic DEMs are reprojected to the local UTM zone as `dem_working.tif`) and DEM derivative images;
  2. `volume_unified.py` — the measurement engine: base contour, caldera rim, depths and volumes.

It follows a **stateless, file-based** workflow: each run is identified by a `processId` and all artifacts are written to disk under a dedicated output folder.

**Current release: v0.5.3.** The measurement engine (`backend/scripts/volume_unified.py`) is unchanged since v0.5.2 (commit `23e45d9`); v0.5.3 adds the GeoJSON rim import to the rim editor.

---

## Repository structure

- `frontend/` — React UI (Create React App)
- `backend/` — Node/Express server (`server.js`)
  - `backend/uploads/` — uploaded DEMs (created automatically, not versioned)
  - `backend/outputs/` — per-run outputs (created automatically, not versioned)
  - `backend/scripts/` — Python scripts invoked by the backend (`backend/scripts/legacy/` holds the MorphoVolc 1.x volume scripts, not used by 2.0)
  - `backend/data/gvp_holocene.json` — frozen GVP snapshot (Volcanoes of the World 5.3.6, Holocene list)
- `benchmark/rims/` — reference rims of the benchmark calderas that are not detected automatically (GeoJSON), with the scripts that regenerate them
- `benchmark/import_test_v0.5.3/` — acceptance test of the GeoJSON rim import
- `paper/figures/` — scripts of the paper figures
- `docs/` — design notes
- `Dockerfile`, `docker-compose.yml` — single-container deployment

---

## Validated runtime versions

The benchmark and paper results were computed in the Docker container:
- Node: **20** (`node:20-bookworm` image)
- Python: **3.11.2** (Debian bookworm)
- Python packages: exact versions in `backend/requirements-v0.5.2-frozen.txt` (`pip freeze` of the container used for v0.5.2)

The Dockerfile installs `backend/requirements.txt` (minimum versions), so a new build may install newer libraries than the frozen ones. For an exact reproduction of the v0.5.2 environment, install `backend/requirements-v0.5.2-frozen.txt`. Running outside Docker is possible, but results to be compared with the published values should come from the container.

---

## Python dependencies

The Docker image installs `backend/requirements.txt` (minimum versions):

```bash
pip install -r backend/requirements.txt
```
Core stack:
- `rasterio >= 1.2`
- `numpy >= 1.21`
- `scikit-image >= 0.18`
- `matplotlib >= 3.4`
- `PyQt5 >= 5.15`
- `reportlab >= 3.6`
- `pyproj >= 3.6`

To reproduce the v0.5.2 environment exactly, install `backend/requirements-v0.5.2-frozen.txt` instead.

> Windows note: `rasterio` may require conda-forge or prebuilt wheels (GDAL/PROJ).

---

## Backend API

Backend runs on `http://localhost:5000`  
Static outputs are served at `http://localhost:5000/outputs`

### Start DEM processing (step 1)
**POST** `/process`

`multipart/form-data` fields:
- `demFile` (file): input DEM (GeoTIFF `.tif`)
- `originalFileName` (text): optional base filename
- `vnum` (text): optional GVP volcano number. Strongly recommended: it selects the presets from the GVP volcano type and provides the centre seed used by the rim detection. It is stored in `meta.json` and reused by step 2.

Returns:
- `{ "message": "Processing started", "processId": "<uuid>" }`

### Poll processing status
**GET** `/processStatus/<processId>`

Returns:
- `{ "status": "processing" }` or `{ "status": "completed" }`

### Mark completion (Python callback)
**POST** `/processComplete/<processId>`

### Health check
**GET** `/health`

---

## Volume estimation (step 2)

**POST** `/calculateVolume`

`multipart/form-data` fields:
- `processId` (text): run of step 1
- `demFile` (file): optional when the run already has `dem_working.tif` (e.g. **Recalculate** after editing the rim)
- `originalFileName` (text): optional; when no file is attached the name is read from `meta.json`
- `baseProfile` (text): optional base preset (default from the GVP mapping)

Runs `backend/scripts/volume_unified.py`. If the run contains `caldera_rim_edited.geojson`, that polygon is used as the caldera rim instead of the automatic one (`rim_source: edited`).

### Results and report
- **GET** `/api/metrics/<processId>?format=json|csv` — metrics file of the run
- **GET** `/api/report/<processId>` — PDF report (regenerated when the results are newer than the PDF)

### Caldera rim
- **GET** `/api/rim/<processId>` — current rim (edited if present, otherwise automatic) as GeoJSON
- **POST** `/api/rim/<processId>` — save an edited rim (GeoJSON Feature, or FeatureCollection with one Feature, with a single Polygon)
- **DELETE** `/api/rim/<processId>` — remove the edited rim (back to the automatic one)

Rim coordinates are lon/lat (EPSG:4326, `[lon, lat]` order); the engine reprojects them to the CRS of `dem_working.tif`.

### GVP lookup
- **GET** `/api/gvp/status`
- **GET** `/api/gvp/search?q=<name>&limit=<n>`
- **GET** `/api/gvp/<vnum>`

---

## Rim editor

From the results panel, **Open and Edit Rim** shows the rim on a hillshade of the DEM. The rim can be edited vertex by vertex, redrawn (vertex by vertex or freehand), reset to the automatic one, or imported from a file with **Import GeoJSON** (v0.5.3). After saving or importing, press **Recalculate** to update the results.

The imported file must contain one Polygon with a single closed ring in lon/lat (EPSG:4326), with all vertices inside the DEM extent of the run (the format of the files in `benchmark/rims/`). The polygon is saved unchanged; the file name and import method are recorded in the GeoJSON `properties`. A confirmation is asked before replacing an existing edited rim.

---

## Output layout

All run artifacts are stored under:
- `backend/outputs/<processId>/`

Main files:
- `meta.json` — original file name, GVP volcano number and type
- `dem_working.tif`, `dem_working_metadata.json` — standardised DEM of step 1
- `metrics_<DEM name>.json` / `.csv` — measurements (areas, depths, volumes, method used, quality flags)
- `volume_results.json` — summary shown in the UI
- `final_doublet_base_vs_caldera_<DEM name>.png` — base contour and caldera rim on the DEM
- `caldera_rim_auto.geojson`, `caldera_rim_edited.geojson` — automatic and edited rim
- `dem_preview.png`, `dem_preview.json` — hillshade and extent used by the rim editor
- PDF report (created by `/api/report`)

---

## Headless execution (recommended)

For server/container environments:
- `MPLBACKEND=Agg`
- `QT_QPA_PLATFORM=offscreen`
- `OPENBLAS_NUM_THREADS=1`

---

## Quick start

### Docker (recommended)
```bash
docker compose build
docker compose up
```
Open `http://localhost:5000`. `backend/uploads/` and `backend/outputs/` are mounted from the host. After a code change, rebuild with `docker compose build --no-cache`: the scripts are copied into the image.

### Development (without Docker)

#### 1) Backend (Node/Express)
```bash
cd backend
npm install
npm start
```
Backend will be available at `http://localhost:5000`.

#### 2) Python interpreter path
The backend reads the Python interpreter from the `PYTHON_BIN` environment variable (or `.env`). Other variables: `PORT`, `UPLOADS_DIR`, `OUTPUTS_DIR`, `FRONTEND_BUILD_DIR`.

#### 3) Frontend (React)
```bash
cd frontend
npm install
npm start
```
Frontend default URL: `http://localhost:3000` (requests are proxied to `http://localhost:5000`).

---

## Known limitations

- Uploaded DEMs are saved in `backend/uploads/` under their original name: do not upload a file that is already in that folder (it would be overwritten while being read). Keep the reference DEMs in a subfolder, e.g. `backend/uploads/benchmark/`.
- The DEM-extent check of the rim import uses the lon/lat envelope of the run DEM, which is larger than the area with valid data.

---

## Example data

The benchmark DEMs (Copernicus GLO-30 via OpenTopography) are not versioned. `benchmark/rims/README.md` lists, for each non-automatic benchmark caldera, the DEM, the GVP volcano number and the reference rim.

---

## License

MIT License — see `LICENSE`.

---

## Citation

If you use this software, please cite the accompanying manuscript and this repository (including the tag/commit used for the results).
