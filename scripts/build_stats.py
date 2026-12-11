"""Feature count and total area per province per wetland class -> stats.json.

Areas are measured from the polygons. The "Area" field is missing in many files and
out of date in the merged ones (every province's water file says 75,733 m2).
Classes overlap a little, so adding them up overstates the total (about 3%).
Usage: python3 build_stats.py <raw_data_dir> <out.json>
"""
import json
import sys
from math import atanh, radians, sin
from pathlib import Path

LAYERS = ["water", "paddy", "marsh", "mangroves", "sand", "coral", "river", "lagoon"]
A, E2 = 6378137.0, 0.0066943799901413165   # WGS84
E = E2 ** 0.5


def _q(lat):
    # Equal-area latitude term, so ring areas are true WGS84 areas rather than spherical ones.
    s = sin(radians(lat))
    return (1 - E2) * (s / (1 - E2 * s * s) + atanh(E * s) / E)


def ring_area(ring):
    return abs(sum(radians(b[0] - a[0]) * (_q(a[1]) + _q(b[1])) for a, b in zip(ring, ring[1:]))) * A * A / 4


def area_of(geom):
    if not geom:
        return 0.0
    if geom["type"] == "GeometryCollection":
        return sum(map(area_of, geom["geometries"]))
    c = geom.get("coordinates") or []
    polys = {"Polygon": [c], "MultiPolygon": c}.get(geom["type"], [])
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
    assert abs(a / 1221600 - 1) < 0.001, a   # 1104.9 m x 1105.7 m
    assert area_of({"type": "Polygon", "coordinates": [sq, sq[::-1]]}) == 0   # hole subtracted
    assert area_of(None) == 0.0


if __name__ == "__main__":
    _selfcheck()
    main(*sys.argv[1:3])
