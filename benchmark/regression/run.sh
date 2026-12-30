#!/usr/bin/env bash
# Compares the version running in the container with an earlier one on the 23
# benchmark volcanoes. Usage, from anywhere:  bash benchmark/regression/run.sh [tag]
set -euo pipefail
cd "$(dirname "$0")/../.."
OLD="${1:-v0.5.3}"
WORK=backend/outputs/_regression
IN=/app/backend/outputs/_regression

if [ "$(docker inspect -f '{{.State.Running}}' morphovolc 2>/dev/null)" != true ]; then
  echo "The container is not running. Start it with: docker compose up -d --build"; exit 1
fi
git rev-parse -q --verify "$OLD^{commit}" >/dev/null || { echo "Tag $OLD not found. Try: git fetch --tags"; exit 1; }
# the container must hold the code of this folder
for f in server.js scripts/volume_unified.py scripts/complete_dem_analysis.py; do
  if [ "$(sha256sum < "backend/$f")" != "$(docker exec morphovolc cat "/app/backend/$f" | sha256sum)" ]; then
    echo "The container holds an older backend/$f. Run: docker compose up -d --build"; exit 1
  fi
done

rm -rf "$WORK"
mkdir -p "$WORK/reference" "$WORK/test"
git archive "$OLD" backend | tar -x -C "$WORK/reference"
cp -r benchmark/regression/compare.py benchmark/regression/cases.csv benchmark/rims "$WORK/test/"
docker exec morphovolc ln -s /app/backend/node_modules "$IN/reference/backend/node_modules"

status=0
docker exec morphovolc /opt/venv/bin/python -u "$IN/test/compare.py" \
  --old "$IN/reference/backend" --new /app/backend \
  --dems /app/backend/uploads/benchmark --rims "$IN/test/rims" --cases "$IN/test/cases.csv" --work "$IN" || status=$?

# the runs are only needed to look into a difference
if [ "$status" = 0 ]; then rm -rf "$WORK/old" "$WORK/new" "$WORK/reference" "$WORK/test"; fi
[ -f "$WORK/result.csv" ] && echo "Written: $WORK/result.csv"
exit "$status"
