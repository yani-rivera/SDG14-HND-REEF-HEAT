# SDG14-HND-REEF-HEAT

**The Reef Remembers Its Colour** · page: https://yani-rivera.github.io/SDG14-HND-REEF-HEAT/

An interactive page that follows heat stress over the Caribbean reefs of Honduras every day from 1985 to 2026, using NOAA Coral Reef Watch's Regional Virtual Station for Honduras. Roatán, Utila, Guanaja and the Cayos Cochinos are inside the station's area.

The page has:
- an illustrated reef that pales toward white as Degree Heating Weeks (DHW) rise;
- the date, the DHW and NOAA's alert level with its risk text;
- Play, a slider, and jumps to 1998, the record peak and the latest day;
- a timeline of every day since 1985 (tap, drag or use the arrow keys);
- every year drawn on one chart, January to December;
- a map of the reefs around Utila, Roatán and Guanaja (Allen Coral Atlas benthic map), with zoom buttons, island outlines and shallow-water depth shading from the satellite bathymetry. The coral/algae areas take the colour of the day you are on. Seagrass, sand, rubble, rock and microalgal mats keep their own colours;
- bars with the area of each bottom type;
- a short note on where the hope is.

## What it shows, and what it does not

- **Heat, not bleaching.** DHW and alert levels describe the *risk* of bleaching and mortality from satellite sea surface temperature. They are not counts of bleached corals made by divers.
- **Regional.** The station covers a whole polygon. Its value is the 90th percentile Coral Bleaching HotSpot inside NOAA's 5 km reef mask, centred at 16.70° N, 85.85° W. Individual reefs can be hotter or cooler.
- **Alert level vs DHW.** NOAA raises an alert level only while the HotSpot is ≥ 1 °C. This is why a day can show "Bleaching watch" while DHW is still above 4. The page says when this happens ("the heat has eased for now…").
- **The map is habitat, not health.** The Allen Coral Atlas maps bottom types from satellite imagery. Making the coral/algae areas pale with DHW is an illustration of risk, not a map of where bleaching happened. The Cayos Cochinos have no mapped reef in this download, so only their islands are drawn.
- **Depth only where the satellite can see.** The bathymetry raster (`roatan_reef_bath.tiff`, ~10 m pixels, read as centimetres, values up to 24.99 m) is reliable only in shallow, clear water; in deep water it returns noise around 12 to 15 m (north of Roatán the sea floor really drops to hundreds of metres). So the page shades only 0 to 10 m. Islands are the no-data holes inside the survey footprint (25 islands of at least 2 ha). The mainland coast touches the edge of the footprint and is not drawn.
- **2026 is incomplete.** The data run to 21 Nov 2026.

## Key numbers (from `out/honduras/yearly_peaks.csv`)

| Year | Peak DHW (°C-weeks) | Highest alert |
|---|---|---|
| 1998 | 9.06 | Alert level 2 |
| 2023 | 20.36 (1 Nov, record) | Alert level 5 |
| 2024 | 19.38 | Alert level 4 |
| 2025 | 16.92 | Alert level 4 |
| 2026 (to 21 Nov) | 10.34 | Alert level 2 |

## Run it

```
pip install pandas pyyaml
python src/run.py                 # uses config/config.yaml
python src/run.py --config other.yaml
```

Outputs go to `out/<station id>/`:
- `index.html`: the page (one file, no external requests);
- `daily_heat.csv`: the parsed daily table;
- `yearly_peaks.csv`: peak DHW, peak date, highest alert, days at Alert level 1 or above, and maximum SST for each year;
- `provenance.json`: script version, run time, input and output SHA-256 hashes, and notes.

CSVs are written as UTF-8 with BOM (`utf-8-sig`). The page is also copied to `docs/index.html` for GitHub Pages.

### GitHub Pages

1. Push the repo (the bathymetry raster is in `.gitignore`: it is over GitHub's 100 MB file limit).
2. Settings → Pages → Source: "Deploy from a branch", branch `main`, folder `/docs`.
3. The page appears at https://yani-rivera.github.io/SDG14-HND-REEF-HEAT/

### Map simplification

The benthic map (19,720 polygons, 26.5 MB) is dissolved by class and simplified with a 40 m tolerance. Patches under 5,000 m² are dropped and holes under 10,000 m² are filled. The share of area kept per class is written to `provenance.json` (`reef_map_qc`): coral/algae 99.7%, seagrass 96.3%, rock 94.1%, microalgal mats 80.9%, sand 69.7%, rubble 58.8%. Sand and rubble lose the most because they come as many small patches. The bars use the full Allen Coral Atlas statistics, not the simplified map. All settings are in `config.yaml` under `reef_map`.

The bathymetry is read at every 2nd pixel, regridded to 50 m in UTM 16N (so it lines up with the reef polygons), turned into a 64-colour PNG (about 180 KB) and embedded as a data URI. Island outlines are simplified at 30 m. Settings are under `reef_map.bathymetry`. To rebuild, put the raster back in `data/`, or remove the `bathymetry` block to build without it.

### Another station

Download a different Regional Virtual Station `.txt` from the NOAA data page into `data/`. Copy the config, then change `station` (id, name, file, URLs, download date) and `page` (title, subtitle, place note, highlight years, hope note). No place names are hard-coded in the code.

## Code layout

```
config/config.yaml   station, page text, alert levels, sources
src/common.py        config, paths, provenance
src/parse.py         reads the CRW header and daily table, checks columns and duplicate dates
src/summary.py       yearly peaks
src/web.py           builds the page and pins the inline script with a CSP sha256 hash
src/run.py           CLI
web/template.html    page layout and styles
web/app.js           interaction (reef colour, charts, play, scrubbing)
src/reefmap.py       dissolves benthic polygons by class, simplifies them, writes compact SVG paths, builds zoom views and labels
data/honduras.txt    the NOAA file, as downloaded 2026-11-23
data/bay_islands_benthic.geojson     Allen Coral Atlas benthic map (user download, CC BY 4.0)
data/bay_islands_statistics.csv      Allen Coral Atlas statistics for the same area
data/roatan_reef_bath.tiff           Allen Coral Atlas bathymetry (472 MB; NOT in the zip, its SHA-256 is in provenance.json)
src/bathy.py         regrids the bathymetry to a 50 m UTM grid aligned with the map, draws island outlines and a small PNG of 0-10 m depth
```

## Mobile and security checks

- Tested at 390 px (phone) and 1000 px (desktop): no sideways scroll, controls at least 44 px, charts redraw only when the width changes, and the touch drag on the timeline does not scroll the page.
- Keyboard: the timeline takes ←/→ (Shift for 30 days), PageUp/PageDown (a year), and Home/End. The slider announces the date, the DHW and the alert level.
- `prefers-reduced-motion`: Play steps a month at a time without animation.
- Content-Security-Policy: `default-src 'none'`. The only script allowed is the page's own inline script, pinned by its SHA-256 hash, with no `unsafe-inline` for scripts. There are no external scripts, fonts, images or network requests (`connect-src 'none'`). Data are embedded as a non-executable JSON block with `</` escaped. Text from the config is HTML-escaped. Links use `rel="noopener noreferrer"`, and the page sends no referrer.

## Sources

1. NOAA Coral Reef Watch. Daily 5km Regional Virtual Station time series: Honduras (v3.1). https://coralreefwatch.noaa.gov/product/vs/data.php — file https://coralreefwatch.noaa.gov/product/vs/data/honduras.txt (downloaded 2026-11-23)
2. Allen Coral Atlas (2022). Imagery, maps and monitoring of the world's tropical coral reefs. Benthic map, satellite-derived bathymetry and statistics for the Bay Islands, CC BY 4.0. https://doi.org/10.5281/zenodo.3833242
3. NOAA Coral Reef Watch. 5km product methodology: DHW over a 12-week (84-day) window, and Bleaching Alert Area levels and their expected impacts. https://coralreefwatch.noaa.gov/product/5km/methodology.php
4. NOAA Coral Reef Watch. Regional Virtual Station description (90th percentile HotSpot, 5 km reef mask). https://coralreefwatch.noaa.gov/product/vs/description.php
5. Healthy Reefs for Healthy People. 2024 Mesoamerican Reef Report Card (McField et al., 2024). https://gcrmn.net/2024/11/08/mesoamerican-report-card-2024/
6. McField, M. and Muniz, I. 2024 Mesoamerican Reef Health Report Card Records Improvement Despite Growing Challenges. Ocean Optimism Summit 2025, OOS2025-1536. https://meetingorganizer.copernicus.org/OOS2025/OOS2025-1536.html
7. CORAL. Reef health showing slight increase in Mesoamerican Reef region (herbivorous fish in the Bay Islands' MPAs). https://coral.org/blog/reef-health-showing-slight-increase-in-mesoamerican-reef-region/

Allen Coral Atlas data are CC BY 4.0: please cite them as in source 2. NOAA Coral Reef Watch data are produced by a U.S. government agency and are in the public domain. Please cite NOAA CRW when you reuse them.

## SDG

- SDG 14 (Life below water), target 14.2 (sustainably manage and protect marine and coastal ecosystems).
- SDG 13 (Climate action).

Version 1.2.0 (1.0.0: heat only; 1.1.0: Allen Coral Atlas reef map; 1.2.0: islands and shallow depth from the bathymetry)
