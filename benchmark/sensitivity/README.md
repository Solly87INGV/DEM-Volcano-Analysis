# Sensitivity of depth and volume to the position of the rim

```bash
bash benchmark/sensitivity/run.sh
```

It needs the container running and the benchmark DEMs in `backend/uploads/benchmark/`. It changes nothing in the app or in earlier runs.

Every reference rim of the benchmark with a measured volume (20 structures: 9 automatic rims, 11 from a criterion, a published map or a tracing; Pagan is left out because its floor is not resolved) is moved at random 500 times for each setting and measured with the functions of the app.

**This is a simulation.** No rim was traced by a person, so the result says how depth and volume respond to a displacement of a given size. It does not say how large the displacement between two operators is.

- **Random displacement:** each point moves along the outward normal by a Gaussian random function of its position along the rim, with mean zero, standard deviation 1, 2 or 3 cells and autocorrelation exp(-ds² / 2L²), L = perimeter / 24. L = perimeter / 12 and / 48 are also run, at 2 cells, to check how much this choice matters.
- **Constant displacement:** the whole rim moves by -3 to +3 cells (positive outwards).
- **Fixed seed:** with the same libraries, the same input gives the same output.
- **Check:** the values of the rims before they are moved are compared with the published ones; a difference beyond rounding is reported as a problem.

Written in `backend/outputs/_sensitivity/`: `sensitivity.csv` (one row for each setting: starting value, 5th percentile, median and 95th percentile of the change, in % or in metres for `z_rim`), `sensitivity_draws.csv` (every simulated rim) and `settings.json`.

## Result (31 December 2026)

Run with v0.6.0 in its container: 20 of 20 structures, no problem reported. The files are in `results/`; `python summary.py` (NumPy, pandas, Matplotlib) makes the figure and the table of the paper from them.

- With a displacement of 2 cells, half the width of the 5th-95th percentile interval of the volume goes from 1% (Aniakchak) to 36% (Fogo), median 9%.
- The volume follows the elevation of the rim reference more than the area in 19 structures of 20 (all but Dolomieu).
- A rim at the foot of the wall is not by itself a sensitive one: 2% at Long Valley, 11% at the outer caldera of Ambrym, 23% at Chaiten.
- With L = perimeter / 12 or / 48 these half widths change by a factor of 0.7 to 1.5; the order of the structures stays almost the same (Spearman 0.98 and 0.99).
