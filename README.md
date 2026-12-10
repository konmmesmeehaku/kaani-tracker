# Cyclone Kaani Tracker

Live dashboard for Severe Cyclonic Storm Kaani (JTWC 06B) approaching the Maldives.
Not an official warning. Follow the Maldives Meteorological Service (MMS) and NDMA.

**Live site:** https://konmmesmeehaku.github.io/kaani-tracker/

## What is on the page
- Countdown, expected wind, surge and waves, MMS alert level, step-by-step timeline.
- Map with: official wind field (from the JTWC warning), rain and waves (model snapshots from 9 Dec),
  **live Meteosat-9 infrared satellite** (EUMETSAT, new image every 15 min), hit-chance map, 82 model tracks.
- "Live model" tab: ECMWF wind map from Windy.
- Island lookup, closest atolls, tide chart, emergency numbers, preparedness checklist.


## Languages
The page is available in English and Dhivehi (Thaana, right-to-left). Use the button in the header, or open
`?lang=dv` / `?lang=en`. The choice is remembered on the device, and a Dhivehi browser opens in Dhivehi.
- `i18n.js` holds all Dhivehi text. Static page text is keyed by `data-i` ids; dynamic text is keyed by its English wording.
- The summary text (headline, paragraph, alert note, timeline steps) has a Dhivehi copy in `LIVE.dv`. It is shown only while
  `LIVE.dv.src` equals the English headline; otherwise the page shows the English summary with a short note.
  When you change the English summary, update `LIVE.dv` (and its `src`) too.
- The Dhivehi wording should be checked by a native speaker before it is relied on for public safety messaging.
- Fonts: Sangu Suruhee for Dhivehi headings (SIL OFL, `fonts/SanguSuruhee-LICENSE.txt`) and Noto Sans Thaana for Dhivehi body text (SIL OFL, `fonts/NotoSansThaana-LICENSE.txt`).

## How it stays up to date
| Part | How |
|---|---|
| Tracks, wind field, distance, "Updated" time | GitHub Action `.github/workflows/update-live.yml` runs hourly (at :07 UTC), runs `scripts/update_live.py`, commits `index.html` and asks Pages to rebuild |
| Live satellite | Loaded by the browser from EUMETSAT EUMETView (`msg_iodc:ir108`), 15-minute images |
| Written summary (headline, wind/surge tiles, steps, alert level, IMD track) | The `ui` and `imd` parts of the `const LIVE={...}` block in `index.html`; edited by hand or by Claude |

The script only changes `asof`, `jtwc.*` and `ui.dist`. If JTWC cannot be fetched or parsed it changes nothing and logs a warning.

Run it by hand: GitHub > Actions > "Update live JTWC data" > Run workflow.
Test the parser locally: `JTWC_FILE=tests/sample_warning_009.txt HTML_FILE=/tmp/test.html python3 scripts/update_live.py`
(copy `index.html` to `/tmp/test.html` first).

## Files
- `index.html` - the whole app (HTML, CSS, JS, `LIVE` data block)
- `vendor/` - Leaflet 1.9.4 (self-hosted)
- `data/`, `wrf/`, `wave/`, `sat/`, `ec_*.png`, `ens_strike.png` - island, atoll and model layers
- `scripts/update_live.py`, `.github/workflows/update-live.yml` - hourly refresh
- `tests/` - sample JTWC warning for the parser

## Sources
JTWC, IMD/RSMC New Delhi, MMS (incl. WRF model), ECMWF open data (CC BY 4.0), NOAA GFS/GEFS,
EUMETSAT Meteosat-9 IODC (c) EUMETSAT, University of Hawaii Sea Level Center, MLSA / World Bank / Ministry of Environment GIS,
Riyaz (2017) island hazard ratings, Census 2022. Map and model package by Amdhan and Eman.
