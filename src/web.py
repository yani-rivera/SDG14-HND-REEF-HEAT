"""Build the single-file interactive page (inline script pinned by a CSP hash)."""
import base64
import hashlib
import html
import json
from datetime import date

from common import p
import reefmap


def payload(cfg, df, rm):
    """Compact daily arrays; DHW stored as integer hundredths."""
    full = df.set_index("date").asfreq("D")
    if full["dhw"].isna().any():
        raise SystemExit("Daily series has gaps; the page expects one row per day")
    return {
        "start": df["date"].min().date().isoformat(),
        "dhw": [int(round(v * 100)) for v in df["dhw"]],
        "baa": [int(v) for v in df["baa"]],
        "highlight": [int(y) for y in cfg["page"]["highlight_years"]],
        "views": [v["box"] for v in rm["views"]],
        "unit_m": rm["unit_m"],
        "levels": [{"name": lv["name"], "risk": lv["risk"]} for lv in cfg["alert_levels"]],
    }


def sources_html(cfg):
    out = []
    for s in cfg["sources"]:
        t, u = html.escape(s["text"]), html.escape(s["url"], quote=True)
        out.append(f'<li>{t} <a href="{u}" rel="noopener noreferrer">{u}</a></li>')
    return "".join(out)


COLORS = {"coral": "#e8735a", "seagrass": "#5f9e63", "sand": "#dcc78f",
          "rubble": "#cbbfa5", "rock": "#8f897e", "mats": "#a9a46c"}


def map_html(cfg, rm):
    """Static SVG + HTML labels + benthic bars (all numbers/escaped names)."""
    paths = "".join(
        (f'<path class="b-{L["id"]}" fill="{COLORS[L["id"]]}" stroke="#b05a44" stroke-width=".6" '
         f'vector-effect="non-scaling-stroke" stroke-opacity=".55" d="{L["d"]}"/>' if L["id"] == "coral" else
         f'<path class="b-{L["id"]}" fill="{COLORS[L["id"]]}" d="{L["d"]}"/>') for L in rm["layers"])
    sh = rm.get("shade")
    shade = ""
    if sh:
        im = sh["img"]
        shade = (f'<image href="{im["href"]}" x="{im["x"]}" y="{im["y"]}" width="{im["w"]}" height="{im["h"]}" '
                 f'preserveAspectRatio="none" style="image-rendering:auto"/>'
                 f'<path fill="#ece6d3" stroke="#a89f86" stroke-width=".7" vector-effect="non-scaling-stroke" d="{sh["land_d"]}"/>')
    svg = (f'<svg id="mapsvg" viewBox="{' '.join(map(str, rm['views'][0]['box']))}" preserveAspectRatio="xMidYMid meet" role="img" aria-labelledby="mapT">'
           f'<title id="mapT">Map of reef bottom types around the Bay Islands of Honduras</title>'
           f'<rect x="{-rm["w"]}" y="{-rm["h"]}" width="{3 * rm["w"]}" height="{3 * rm["h"]}" fill="#bcdcea"/>{shade}{paths}</svg>')
    labels = "".join(
        f'<span class="lbl" data-x="{lb["x"]}" data-y="{lb["y"]}">{html.escape(lb["name"])}</span>'
        for lb in rm["labels"])
    scale = '<div class="sb" aria-hidden="true"><i id="sbBar"></i><span id="sbTxt"></span></div>'
    btns = "".join(
        f'<button type="button" data-view="{k}" aria-pressed="{"true" if k == 0 else "false"}">{html.escape(v["name"])}</button>'
        for k, v in enumerate(rm["views"]))
    rows = []
    top = max(b["km2"] for b in rm["benthic"])
    for b in rm["benthic"]:
        rows.append(
            f'<div class="brow"><span class="bname"><i class="sw b-{b["id"]}" style="background:{COLORS.get(b["id"], "#ccc")}"></i>'
            f'{html.escape(b["name"])}</span><span class="bbar"><i class="b-{b["id"]}" style="width:{b["km2"] / top * 100:.1f}%;background:{COLORS.get(b["id"], "#ccc")}"></i></span>'
            f'<span class="bval">{b["km2"]:.1f} km²</span></div>')
    return (f'<div class="ctrl views" role="group" aria-label="Zoom to">{btns}</div>'
            f'<div class="map" id="map" style="aspect-ratio:{rm["views"][0]["box"][2]}/{rm["views"][0]["box"][3]}">{svg}{labels}{scale}</div>'), "".join(rows)


def build(cfg, head, df, dest):
    tpl = p("web/template.html").read_text(encoding="utf-8")
    js = p("web/app.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode()
    rm = reefmap.build(cfg)
    data = json.dumps(payload(cfg, df, rm), separators=(",", ":")).replace("</", "<\\/")
    pg = cfg["page"]
    map_fig, map_rows = map_html(cfg, rm)
    centre = f"{abs(head['lat']):.2f}° N, {abs(head['lon']):.2f}° W"
    rep = {
        "__SCRIPT_HASH__": f"sha256-{digest}",
        "__TITLE__": html.escape(pg["title"]),
        "__SUBTITLE__": html.escape(pg["subtitle"]),
        "__HOPE__": html.escape(pg["hope_note"].strip()),
        "__PLACE_NOTE__": html.escape(pg["place_note"]),
        "__MMM__": f"{head['mmm']:.1f}",
        "__CENTRE__": centre,
        "__FIRST__": df["date"].min().strftime("%d %b %Y"),
        "__LAST__": df["date"].max().strftime("%d %b %Y"),
        "__SOURCES__": sources_html(cfg),
        "__VERSION__": html.escape(cfg["version"]),
        "__BUILT__": date.today().isoformat(),
        "__MAP_TITLE__": html.escape(cfg["reef_map"]["title"]),
        "__MAP_NOTE__": html.escape(cfg["reef_map"]["note"]),
        "__MAP_FIG__": map_fig,
        "__MAP_ROWS__": map_rows,
        "__REEF_KM2__": f"{rm['reef_km2']:.0f}",
        "__DATA__": data,
    }
    for k, v in rep.items():
        tpl = tpl.replace(k, v)
    tpl = tpl.replace("__SCRIPT__", js)  # last, so the script itself is never rewritten
    if "__" in tpl.replace("__proto__", ""):
        left = sorted({w for w in tpl.split() if w.startswith("__") and w.endswith("__")})
        if left:
            raise SystemExit(f"Unfilled placeholders: {left}")
    dest.write_text(tpl, encoding="utf-8")
    return dest, rm["_qc"]
