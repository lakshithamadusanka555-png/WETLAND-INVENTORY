#!/usr/bin/env bash
# Build data/raw GeoJSON -> tiles/wetlands.pmtiles (one vector layer per wetland class)
# and tiles/stats.json (feature count + area per province per class).
# Needs: tippecanoe >= 2.17 (writes .pmtiles directly), python3.
set -euo pipefail
cd "$(dirname "$0")/.."
RAW=data
OUT=tiles
mkdir -p "$OUT"

args=()
for layer in water paddy marsh mangroves sand coral river lagoon; do
  for f in "$RAW"/*Province/"${layer}"_areas.geojson; do
    [ -s "$f" ] && args+=(-L "{\"file\":\"$f\",\"layer\":\"$layer\"}")
  done
done
args+=(-L "{\"file\":\"$RAW/protected areas/protected_areas.geojson\",\"layer\":\"protected\"}")

# -Z5..-z14: whole island at z5-7, field detail by z14.
# drop/coalesce keeps low-zoom tiles under 500 KB; full detail is kept at max zoom.
tippecanoe -o "$OUT/wetlands.pmtiles" --force \
  -Z5 -z14 \
  --drop-densest-as-needed --coalesce-densest-as-needed --extend-zooms-if-still-dropping \
  --detect-shared-borders --simplify-only-low-zooms \
  --attribution "Protected areas: UNEP-WCMC & IUCN WDPA" \
  --name "National Wetland Inventory of Sri Lanka" \
  "${args[@]}"

python3 scripts/build_stats.py "$RAW" "$OUT/stats.json"
ls -lh "$OUT"
