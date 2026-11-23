"""Benthic habitat map of the reefs as compact SVG paths (Allen Coral Atlas)."""
import geopandas as gpd
import pandas as pd

import bathy
from pyproj import Transformer
from shapely.geometry import MultiPolygon, Polygon

from common import p

CLASS_IDS = {"Coral/Algae": "coral", "Seagrass": "seagrass", "Sand": "sand",
             "Rubble": "rubble", "Rock": "rock", "Microalgal Mats": "mats"}


def _clean(geom, min_area, min_hole):
    parts = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    out = []
    for pg in parts:
        if pg.is_empty or pg.area < min_area:
            continue
        holes = [r for r in pg.interiors if Polygon(r).area >= min_hole]
        out.append(Polygon(pg.exterior, holes))
    return out


def _ring_d(coords, tx):
    pts = [tx(x, y) for x, y in coords[:-1]]
    if len(pts) < 3:
        return ""
    d = [f"M{pts[0][0]} {pts[0][1]}"]
    px, py = pts[0]
    rel = []
    for x, y in pts[1:]:
        if (x, y) != (px, py):
            rel.append(f"{x - px} {y - py}")
            px, py = x, y
    return d[0] + "l" + " ".join(rel) + "z" if rel else ""


def build(cfg):
    rm = cfg["reef_map"]
    g = gpd.read_file(p(rm["benthic"]))
    utm = g.estimate_utm_crs()
    g = g.to_crs(utm)
    if "class" not in g.columns:
        raise SystemExit("benthic file needs a 'class' column")
    unknown = set(g["class"]) - set(CLASS_IDS)
    if unknown:
        raise SystemExit(f"Unknown benthic classes: {unknown}")
    area_in = g.area.groupby(g["class"]).sum()
    d = g.dissolve("class").reset_index()
    d["geometry"] = d.simplify(rm["simplify_m"], preserve_topology=True)

    minx, miny, maxx, maxy = d.total_bounds
    pad = rm["pad_m"]
    minx, miny, maxx, maxy = minx - pad, miny - pad, maxx + pad, maxy + pad
    unit = rm["unit_m"]                               # metres per SVG unit
    W, H = round((maxx - minx) / unit), round((maxy - miny) / unit)
    tx = lambda x, y: (round((x - minx) / unit), round((maxy - y) / unit))

    to_utm = Transformer.from_crs("EPSG:4326", utm, always_xy=True)
    layers, area_out = [], {}
    order = ["sand", "rubble", "rock", "mats", "seagrass", "coral"]
    for _, r in d.iterrows():
        cid = CLASS_IDS[r["class"]]
        polys = _clean(r.geometry, rm["min_area_m2"], rm["min_hole_m2"])
        area_out[r["class"]] = sum(pg.area for pg in polys)
        rings = []
        for pg in polys:
            rings.append(_ring_d(list(pg.exterior.coords), tx))
            rings += [_ring_d(list(i.coords), tx) for i in pg.interiors]
        layers.append({"id": cid, "name": r["class"], "d": "".join(x for x in rings if x)})
    layers.sort(key=lambda L: order.index(L["id"]))

    labels = []
    views = []
    aspect = None                                     # set by the first view
    for v in rm["views"]:
        if "bbox" not in v:
            aspect = aspect or W / H
            views.append({"name": v["name"], "box": [0, 0, W, H]})
            continue
        x0, y0, x1, y1 = v["bbox"]
        bx0, by0 = to_utm.transform(x0, y0)
        bx1, by1 = to_utm.transform(x1, y1)
        inside = d.clip((bx0, by0, bx1, by1))
        if inside.is_empty.all():
            raise SystemExit(f"view {v['name']}: no reef inside bbox")
        if v.get("label"):
            cx_, cy_ = inside.union_all().convex_hull.centroid.coords[0]
            sx, sy = tx(cx_, cy_)
            labels.append({"name": v["name"], "x": sx, "y": sy})
        a, b, c2, e = inside.total_bounds
        (ux0, uy1), (ux1, uy0) = tx(a - pad, b - pad), tx(c2 + pad, e + pad)
        vw, vh = ux1 - ux0, uy1 - uy0
        if aspect is None:
            aspect = vw / vh
        elif vw / vh < aspect:
            nw = vh * aspect; ux0 -= (nw - vw) / 2; vw = nw
        else:
            nh = vw / aspect; uy0 -= (nh - vh) / 2; vh = nh
        views.append({"name": v["name"], "box": [round(ux0), round(uy0), round(vw), round(vh)]})

    shade = None
    if rm.get("bathymetry"):
        shade = bathy.build(rm["bathymetry"], rm["views"][0]["bbox"], utm, tx, unit, (minx, maxy))

    km = rm["scalebar_km"]
    stats = pd.read_csv(p(rm["statistics"]))
    benthic = stats[stats["class_type"] == "benthic"].sort_values("cover_sqkm", ascending=False)
    kept = {k: round(area_out.get(k, 0) / max(area_in.get(k, 1), 1) * 100, 1) for k in area_in.index}
    return {
        "w": W, "h": H, "layers": layers, "labels": labels,
        "views": views,
        "shade": shade,
        "unit_m": unit,
        "benthic": [{"id": CLASS_IDS.get(r.class_name, ""), "name": r.class_name,
                     "km2": float(r.cover_sqkm), "frac": float(r.cover_fraction)}
                    for r in benthic.itertuples()],
        "reef_km2": float(stats.loc[stats["class_type"] == "reefextent", "cover_sqkm"].sum()),
        "_qc": {"utm": str(utm), "area_kept_pct": kept, "path_chars": sum(len(L["d"]) for L in layers),
                "bathymetry": shade["_qc"] if shade else None},
    }
