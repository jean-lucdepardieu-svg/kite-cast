# KiteCast history backend

A small Python service that gives [`windmap.html`](../windmap.html) a **rolling 24-hour
wind history** per spot, drawn as a sparkline in each station popup. The browser can't keep
shared history on its own — this does.

It **reuses the exact same data sources and token** the map already calls (NWS, NOAA
CO-OPS, Open-Meteo, Synoptic), so there's nothing new to configure.

## How it works

- **Polls every 5 min** for a live reading per spot — the 6 official stations, all 17
  coves, and every active Synoptic **PWS / mesonet** station in the county box.
- **Stores** readings in `history.db` (SQLite), keyed by the *same* spot id the map uses
  as its marker key, so `/api/history?spot=<id>` joins cleanly to a marker.
- **Rolling 24h:** every poll prunes anything older than 24h. A **midnight
  (America/New_York) maintenance** job does a thorough prune + `VACUUM`.
- **Backfills 24h on startup** (CO-OPS range, NWS observations list, Open-Meteo
  `past_hours`, Synoptic timeseries) so sparklines are populated immediately, not hours
  later.
- Offline NDBC buoys (44040/44039/44022) carry no live value, so they're skipped — same as
  the map.

## Run

```bash
cd server
pip install -r requirements.txt
uvicorn app:app --port 8000
```

Then open the map served same-origin (so the API needs no extra setup):

```
http://localhost:8000/?key=YOUR_GOOGLE_KEY
```

To use the backend while opening `windmap.html` straight from disk instead, point the page
at it with a URL param: `windmap.html?key=...&history=http://localhost:8000`.

## API

| Endpoint | Returns |
|---|---|
| `GET /api/history?spot=<id>` | `{spot, name, kind, readings:[{ts, speed_kn, gust_kn, dir_deg}]}` — last 24h, oldest→newest. `ts` is epoch seconds (UTC). |
| `GET /api/spots` | All spots with in-window data (id, kind, name, coords, point count, last ts). |
| `GET /api/health` | `{ok, spots}`. |
| `GET /` | Serves `windmap.html`. |

## Files

| File | Role |
|---|---|
| `config.py` | Stations, coves, bbox, token, units — ported from `windmap.html`. Keep in sync. |
| `sources.py` | Async fetchers (latest + range/backfill) per source. |
| `store.py` | SQLite layer: upsert, 24h read, prune, vacuum. |
| `poller.py` | `poll_once()` and `backfill()` orchestration. |
| `app.py` | FastAPI app, endpoints, scheduler, static page mount. |
