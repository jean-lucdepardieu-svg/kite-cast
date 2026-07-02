# KiteCast — Fairfield County, CT wind-station map

A single self-contained page, [`windmap.html`](windmap.html), that plots **real
wind-reading stations across Fairfield County, CT** at their **exact** coordinates on a
styled Google Map and shows live wind where the source allows it. 
No build step, no backend — just open the file in a browser.

## Quick start

Open with your keys as URL params (easiest):

```
windmap.html?key=YOUR_GOOGLE_MAPS_API_KEY&synoptic=YOUR_SYNOPTIC_TOKEN
```

Or copy `config.local.example.js` to `config.local.js`, paste your keys there, and just
double-click `windmap.html`. `config.local.js` is git-ignored so your keys never get
committed.

## What's on the map

**Verified official stations** (always shown, exact coordinates, with source links):

| ID      | Station                                          | Lat     | Lon      | Live?            |

| KBDR    | Sikorsky Memorial Airport (Stratford/Bridgeport) | 41.1635 | -73.1262 | yes (NWS)        |
| KDXR    | Danbury Municipal Airport                        | 41.3715 | -73.4822 | yes (NWS)        |
| 8467150 | Bridgeport, CT — NOAA PORTS                      | 41.1740 | -73.1810 | yes (CO-OPS)     |
| 44040   | Western Long Island Sound (NDBC)                 | 40.9560 | -73.5800 | seasonal/offline |
| 44039   | Central Long Island Sound (NDBC)                 | 41.1380 | -72.6550 | seasonal/offline |
| 44022   | Execution Rocks (NDBC)                           | 40.8830 | -73.7280 | seasonal/offline |

Excluded on purpose: **8468448 South Norwalk** (tide-only, no wind) and **KOXC Oxford**
(New Haven County, not Fairfield).

**PWS / mesonet layer** — when a Synoptic token is present, every active wind-reporting
station inside the county bounding box is drawn as a wind-barb arrow (rotated to wind
direction, colored by the knots ramp). The speed is not shown on the arrow itself — click
the arrow to see the wind speed in the popup. Forecast is included in a separate dropdown within.

## Data sources (all client-side, CORS-friendly)

- **NWS** `api.weather.gov` — KBDR / KDXR airport observations
- **NOAA CO-OPS** `datagetter` `product=wind` — Bridgeport PORTS 8467150
- **Synoptic Data** Mesonet API — PWS / mesonet layer
- **US Census TIGERweb** — Fairfield County outline overlay (best-effort framing)
- **Google Maps JavaScript API** — base map

NDBC buoy realtime text isn't browser-accessible (CORS) and those buoys are currently
offline anyway, so they appear as located-but-no-value markers — honest to their real
state.

## Notes

- Markers/values refresh every ~5 minutes.
- Use the **Stations** legend (top-left) to toggle the Official / PWS / Buoy layers.
- The knots color legend (top) and the marker colors share one ramp.
- **My gear** (button, top-right): choose your **skill** (Beginner / Intermediate /
  Advanced), enter your **weight**, and list the **kite sizes** and **twin-tip sizes** you
  own. 
  Saved in the browser (`localStorage`), so it persists across visits. 
  Every station popup then shows a **kite + twin-tip recommendation** for that station's live wind. The
  model is anchored to the rider kite-sizing chart (weight band × skill → kite size for
  15–20 kn and twin-tip length); kite size is scaled to the actual wind by
  `kite(w) = chartKite × (17.5 / w)^1.3`, with the gust-derated effective wind. 
  When your own gear has no well-powered match, the popup adds an **"If you had any gear"** line with
  the chart-ideal kite/twin-tip. The `CHART` table lives at the top of the gear section in
  `windmap.html`.
- **Cove wind vectors**: a stationary wind arrow sits in each named cove / harbor / tidal
  inlet along the shore, ordered west→east from **Greenwich (Captain Harbor)** to the
  **mouth of the Housatonic River (Stratford)** — 17 points in all. Each arrow points
  downwind and is colored by the knots ramp; the speed is not labelled on the arrow — it
  appears in the popup only when you click the arrow. Values come
  from Open-Meteo point forecasts (no key, refreshed every ~5 min). Toggle the layer from
  the **Cove wind vectors** row in the Stations legend. Coordinates are from USGS GNIS /
  NOAA where available; a few minor inlets (Pine Creek, Cedar Creek, Gorham Pond) are
  omitted for lack of an authoritative coordinate. The list lives in the `COVES` array in
  `windmap.html`.

## 24-hour history (popup line chart)

Every station popup shows a **last-24h line chart** of wind speed (with a faint gust band),
colored by the same knots ramp, sitting between the timestamp and the **Your gear** section.
It draws from whichever of two sources is available — so the chart **always shows**, even
when you just double-click `windmap.html`:

1. **Client-side default — no setup.** The page fetches the past 24h of hourly wind for the
   clicked point straight from **Open-Meteo** (no key, CORS-friendly — the same source the
   cove vectors use). This works from `file://` with nothing else running.
2. **Optional Python backend — true recorded sensor history.** The service in
   [`server/`](server/) records a **rolling 24-hour history** for every spot (official
   stations, all 17 coves, and the dynamic PWS layer) from the real sensors and serves it as
   JSON. When the page is served by it, popups use this recorded history instead of the
   model.

```bash
cd server
pip install -r requirements.txt
uvicorn app:app --port 8000
# then open http://localhost:8000/?key=YOUR_GOOGLE_KEY   (popups now use recorded history)
```

The backend polls every ~5 min, keeps a rolling 24h (pruned continuously, with a thorough
prune + compaction at **midnight America/New_York**), and backfills 24h on startup. It
reuses the **same data sources and Synoptic token** the map already uses — nothing extra to
configure. To use it while opening `windmap.html` from disk, point the page at it:
`windmap.html?key=...&history=http://localhost:8000`. See [`server/README.md`](server/README.md)
for the API and file layout.
