"""Feature count and total area per province per wetland class -> stats.json.

Areas are measured from the polygons. The "Area" field is missing in many files and
out of date in the merged ones (every province's water file says 75,733 m2).
Usage: python3 build_stats.py <raw_data_dir> <out.json>
"""
import json
import sys
from math import radians, sin
from pathlib import Path

LAYERS = ["water", "paddy", "marsh", "mangroves", "sand", "coral", "river", "lagoon"]
R2 = 6371008.8 ** 2


def ring_area(ring):
    # Spherical area (same method as turf.area, which the buffer tool uses); within ~0.7% of the ellipsoid.
    return abs(sum(
        radians(b[0] - a[0]) * (2 + sin(radians(a[1])) + sin(radians(b[1])))
        for a, b in zip(ring, ring[1:])
    )) * R2 / 2


def area_of(geom):
    if not geom:
        return 0.0
    if geom["type"] == "GeometryCollection":
        return sum(map(area_of, geom["geometries"]))
    polys = {"Polygon": lambda c: [c], "MultiPolygon": lambda c: c}.get(geom["type"], lambda c: [])(geom.get("coordinates"))
    return sum(ring_area(p[0]) - sum(map(ring_area, p[1:])) for p in polys if p)


def summarise(path):
    feats = json.loads(Path(path).read_text())["features"]
    return {"features": len(feats), "area_sqm": round(sum(area_of(f.get("geometry")) for f in feats))}


def main(raw, out):
    stats = {}
    for prov_dir in sorted(Path(raw).glob("*Province")):
        stats[prov_dir.name] = {
            layer: summarise(f)
            for layer in LAYERS
            if (f := prov_dir / f"{layer}_areas.geojson").is_file() and f.stat().st_size
        }
        print(prov_dir.name, {k: v["features"] for k, v in stats[prov_dir.name].items()}, flush=True)
    pa = Path(raw) / "protected areas" / "protected_areas.geojson"
    if pa.is_file():
        stats["protected areas"] = {"protected": summarise(pa)}
    Path(out).write_text(json.dumps(stats, indent=1))


def _selfcheck():
    sq = [[80, 7], [80.01, 7], [80.01, 7.01], [80, 7.01], [80, 7]]
    a = area_of({"type": "Polygon", "coordinates": [sq]})
    assert abs(a / 1227200 - 1) < 0.01, a   # ~1.1 km x 1.1 km
    assert area_of({"type": "Polygon", "coordinates": [sq, sq[::-1]]}) == 0   # hole subtracted
    assert area_of(None) == 0.0


if __name__ == "__main__":
    _selfcheck()
    main(*sys.argv[1:3])
