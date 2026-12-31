#!/usr/bin/env bash
# Moves the rims of the benchmark at random and measures how depth and volume
# change. Usage, from anywhere:  bash benchmark/sensitivity/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
WORK=backend/outputs/_sensitivity
IN=/app/backend/outputs/_sensitivity

if [ "$(docker inspect -f '{{.State.Running}}' morphovolc 2>/dev/null)" != true ]; then
  echo "The container is not running. Start it with: docker compose up -d --build"; exit 1
fi
for f in server.js scripts/volume_unified.py scripts/complete_dem_analysis.py; do
  if [ "$(sha256sum < "backend/$f")" != "$(docker exec morphovolc cat "/app/backend/$f" | sha256sum)" ]; then
    echo "The container holds an older backend/$f. Run: docker compose up -d --build"; exit 1
  fi
done

rm -rf "$WORK"
mkdir -p "$WORK/test"
cp -r benchmark/sensitivity/rim_sensitivity.py benchmark/sensitivity/cases.csv benchmark/regression/compare.py benchmark/rims "$WORK/test/"

status=0
docker exec morphovolc /opt/venv/bin/python -u "$IN/test/rim_sensitivity.py" --backend /app/backend \
  --dems /app/backend/uploads/benchmark --rims "$IN/test/rims" --cases "$IN/test/cases.csv" --work "$IN" "$@" || status=$?

rm -rf "$WORK/app" "$WORK/test"
[ -f "$WORK/sensitivity.csv" ] && echo "Written in $WORK: sensitivity.csv, sensitivity_draws.csv, settings.json"
exit "$status"
