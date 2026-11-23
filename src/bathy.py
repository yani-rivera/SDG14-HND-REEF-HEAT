"""Shallow-water depth shading and island outlines from a satellite-derived bathymetry raster.

The raster (Allen Coral Atlas style) stores depth in centimetres, 0 = no data. Inside the
survey footprint, no-data holes are land; values in deep water are not reliable, so only
depths down to `shallow_max_m` are drawn.
"""
import base64
import io

import geopandas as gpd
import numpy as np
import rasterio
from PIL import Image
from rasterio import features
from rasterio.enums import Resampling
from rasterio.transform import Affine
from scipy import ndimage
from shapely.geometry import shape

from common import p


def _read(cfg_b, bbox):
    with rasterio.open(p(cfg_b["raster"])) as s:
        win = rasterio.windows.from_bounds(*bbox, transform=s.transform).round_offsets().round_lengths()
        f = cfg_b["decimate"]
        out = (int(win.height // f), int(win.width // f))
        a = s.read(1, window=win, out_shape=out, resampling=Resampling.nearest)
        t = s.window_transform(win) * Affine.scale(win.width / out[1], win.height / out[0])
        return a, t, s.crs


def _to_grid(a, t, crs, utm, origin, unit_m, res_m, bbox):
    """Reproject onto a north-up UTM grid aligned with the SVG (origin = SVG 0,0)."""
    from pyproj import Transformer
    from rasterio.warp import reproject
    tr = Transformer.from_crs("EPSG:4326", utm, always_xy=True)
    xs, ys = tr.transform([bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]])
    ox, oy = origin
    step = res_m / unit_m                                   # SVG units per output pixel
    c0 = int(np.floor((min(xs) - ox) / res_m)); c1 = int(np.ceil((max(xs) - ox) / res_m))
    r0 = int(np.floor((oy - max(ys)) / res_m)); r1 = int(np.ceil((oy - min(ys)) / res_m))
    dst_t = Affine(res_m, 0, ox + c0 * res_m, 0, -res_m, oy - r0 * res_m)
    out = np.zeros((r1 - r0, c1 - c0), dtype=a.dtype)
    reproject(a, out, src_transform=t, src_crs=crs, dst_transform=dst_t, dst_crs=utm,
              src_nodata=0, dst_nodata=0, resampling=Resampling.nearest)
    place = {"x": round(c0 * step, 2), "y": round(r0 * step, 2),
             "w": round((c1 - c0) * step, 2), "h": round((r1 - r0) * step, 2)}
    return out, dst_t, place


def build(cfg_b, bbox, utm, tx, unit_m, origin):
    a, t, crs = _read(cfg_b, bbox)
    a, t, place = _to_grid(a, t, crs, utm, origin, unit_m, cfg_b["grid_m"], bbox)
    crs = utm
    nodata = a == 0
    data = ~nodata
    footprint = ndimage.binary_fill_holes(data)
    land = footprint & nodata
    px_m = abs(t.a)
    lab, n = ndimage.label(land)
    sizes = ndimage.sum(land, lab, range(1, n + 1)) * px_m * px_m
    keep = np.isin(lab, 1 + np.flatnonzero(sizes >= cfg_b["min_island_m2"]))

    polys = [shape(g) for g, v in features.shapes(keep.astype("uint8"), mask=keep, transform=t) if v == 1]
    islands = gpd.GeoDataFrame(geometry=polys, crs=utm)
    islands["geometry"] = islands.simplify(cfg_b["simplify_m"], preserve_topology=True)
    rings = []
    for g in islands.geometry:
        for pg in getattr(g, "geoms", [g]):
            for ring in [pg.exterior, *pg.interiors]:
                pts = [tx(x, y) for x, y in ring.coords[:-1]]
                if len(pts) < 3:
                    continue
                d = f"M{pts[0][0]} {pts[0][1]}l" + " ".join(
                    f"{x1 - x0} {y1 - y0}" for (x0, y0), (x1, y1) in zip(pts, pts[1:])) + "z"
                rings.append(d)

    # shallow shading: 0 m -> light turquoise, shallow_max_m -> transparent
    depth = a / 100.0
    smax = cfg_b["shallow_max_m"]
    show = data & (depth <= smax)
    k = np.clip(depth / smax, 0, 1)
    c0, c1 = np.array(cfg_b["colour_shallow"]), np.array(cfg_b["colour_deep"])
    rgb = (c0[None, None, :] * (1 - k[..., None]) + c1[None, None, :] * k[..., None]).astype("uint8")
    alpha = np.where(show, (230 * (1 - k) ** 0.7).astype("uint8"), 0).astype("uint8")
    img = Image.fromarray(np.dstack([rgb, alpha]), "RGBA")
    img = img.quantize(colors=64, method=Image.Quantize.FASTOCTREE)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    uri = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return {
        "land_d": "".join(rings),
        "img": {"href": uri, **place},
        "_qc": {"pixel_m": round(px_m, 1), "islands": int(len(islands)),
                "png_kb": round(len(buf.getvalue()) / 1024, 1),
                "land_chars": sum(len(r) for r in rings),
                "shallow_pct_of_data": round(float(show.sum() / max(data.sum(), 1) * 100), 1)},
    }
