# Same values as before?

`run.sh` runs the 23 benchmark volcanoes through the version in the container and through an earlier one (v0.5.3 by default), one after the other, and compares every value of the run record, the reprojected DEM and the automatic rim. Volcanoes with a reference rim (`benchmark/rims/`) are measured twice: with the automatic rim and with the reference one. Only the time of the run may differ.

```bash
docker compose up -d --build
bash benchmark/regression/run.sh
```

The DEMs listed in `cases.csv` must be in `backend/uploads/benchmark/`; they are read, never changed. The outcome is written to `backend/outputs/_regression/result.csv` and, if something differs, `differences.txt`.
