"""Convertit world-atlas countries-110m (TopoJSON) en chemins SVG projetes
(Natural Earth I), + boite englobante par pays. Sortie : pwa-carte.json"""
import json, math, sys
src, out = sys.argv[1], sys.argv[2]
topo = json.load(open(src))
sx, sy = topo["transform"]["scale"]; tx, ty = topo["transform"]["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0; pts = []
    for dx, dy in arc:
        x += dx; y += dy
        pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)

def arc_pts(i):
    return arcs[i] if i >= 0 else arcs[~i][::-1]

def ring(idx):
    pts = []
    for k, i in enumerate(idx):
        a = arc_pts(i)
        pts.extend(a if k == 0 else a[1:])
    return pts

def proj(lon, lat):
    l, p = math.radians(lon), math.radians(lat)
    p2 = p * p; p4 = p2 * p2
    x = l * (0.8707 - 0.131979 * p2 + p4 * (-0.013791 + p4 * (0.003971 * p2 - 0.001529 * p4)))
    y = p * (1.007226 + p2 * (0.015085 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4)))
    return x, y

S = 100.0   # echelle : x dans [-~273, ~273]
pays = {}
for g in topo["objects"]["countries"]["geometries"]:
    gid = g.get("id")
    if gid is None or gid == "010":          # sans code / Antarctique
        continue
    polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
    d = []; xs = []; ys = []
    for poly in polys:
        for r in poly:
            rr = ring(r)
            if any(abs(rr[k][0] - rr[k-1][0]) > 180 for k in range(1, len(rr))):
                rr = [(lo + 360 if lo < 0 else lo, la) for lo, la in rr]   # anneau a cheval sur 180°
            pts = [proj(lo, la) for lo, la in rr]
            pts = [(round(x * S, 1), round(-y * S, 1)) for x, y in pts]
            # simplification legere : on retire les points consecutifs identiques
            simp = [pts[0]]
            for p in pts[1:]:
                if p != simp[-1]:
                    simp.append(p)
            if len(simp) < 3:
                continue
            xs += [min(p[0], 271) for p in simp]; ys += [p[1] for p in simp]
            d.append("M" + "L".join(f"{x:g} {y:g}" for x, y in simp) + "Z")
    if d:
        pays[gid] = {"d": "".join(d), "b": [min(xs), min(ys), max(xs), max(ys)],
                     "n": g.get("properties", {}).get("name", "")}
json.dump(pays, open(out, "w"), separators=(",", ":"))
print(len(pays), "pays")
