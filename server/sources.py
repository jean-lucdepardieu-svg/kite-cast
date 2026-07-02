"""Async wind fetchers — one per source, mirroring the URLs/units of ``windmap.html``.

Every fetcher returns a list of *reading* dicts ready for ``store.upsert_reading``:
    {spot_id, kind, name, lat, lng, src, obs_ts, speed_kn, gust_kn, dir_deg}
``obs_ts`` is epoch seconds (UTC) parsed from the source's own observation time, so polling
faster than a source updates re-writes the same row rather than adding duplicates.

Each fetcher has a ``latest`` mode (one point, for the 5-min poll) and a range mode
(``latest=False`` / the ``*_range`` calls, for the one-time startup backfill of 24h).
"""
import time
from datetime import datetime, timezone

from config import (
    COUNTY_BBOX, COVES, KMH_TO_KN, MS_TO_KN, NWS_USER_AGENT,
    OFFICIAL_STATIONS, RETENTION_HOURS, SYNOPTIC_TOKEN,
)

NWS_HEADERS = {"Accept": "application/geo+json", "User-Agent": NWS_USER_AGENT}


# ---- helpers ---------------------------------------------------------------
def _epoch(s):
    """Parse an ISO / 'YYYY-MM-DD HH:MM' time to epoch seconds; tz-naive => UTC."""
    if not s:
        return None
    s = str(s).strip().replace("Z", "+00:00")
    if " " in s and "T" not in s:
        s = s.replace(" ", "T", 1)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _at(seq, i):
    return seq[i] if seq and i < len(seq) else None


def _reading(meta, ts, speed, gust, dir_deg):
    return {
        "spot_id": meta["id"], "kind": meta["kind"], "name": meta["name"],
        "lat": meta["lat"], "lng": meta["lng"], "src": meta["src"],
        "obs_ts": ts, "speed_kn": _num(speed), "gust_kn": _num(gust),
        "dir_deg": _num(dir_deg),
    }


def _nws_kn(q):
    """NWS quantity {value, unitCode} -> knots (m/s or km/h source units)."""
    if not q or q.get("value") is None:
        return None
    v = q["value"]
    uc = q.get("unitCode") or ""
    return v * (KMH_TO_KN if "km_h" in uc else MS_TO_KN)


# ---- NWS (KBDR, KDXR) ------------------------------------------------------
async def fetch_nws_latest(client, st):
    r = await client.get(
        f"https://api.weather.gov/stations/{st['id']}/observations/latest",
        headers=NWS_HEADERS,
    )
    r.raise_for_status()
    p = (r.json() or {}).get("properties") or {}
    ts = _epoch(p.get("timestamp"))
    if ts is None:
        return []
    return [_reading(st, ts, _nws_kn(p.get("windSpeed")), _nws_kn(p.get("windGust")),
                     (p.get("windDirection") or {}).get("value"))]


async def fetch_nws_range(client, st, start_iso):
    r = await client.get(
        f"https://api.weather.gov/stations/{st['id']}/observations",
        params={"start": start_iso}, headers=NWS_HEADERS,
    )
    r.raise_for_status()
    out = []
    for f in (r.json() or {}).get("features") or []:
        p = f.get("properties") or {}
        ts = _epoch(p.get("timestamp"))
        if ts is None:
            continue
        out.append(_reading(st, ts, _nws_kn(p.get("windSpeed")), _nws_kn(p.get("windGust")),
                            (p.get("windDirection") or {}).get("value")))
    return out


# ---- NOAA CO-OPS (Bridgeport PORTS 8467150) --------------------------------
async def fetch_coops(client, st, latest=True):
    params = {"product": "wind", "station": st["id"], "units": "english",
              "time_zone": "gmt", "format": "json"}
    if latest:
        params["date"] = "latest"
    else:
        params["range"] = str(RETENTION_HOURS)   # hours
    r = await client.get(
        "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter", params=params)
    r.raise_for_status()
    out = []
    for o in (r.json() or {}).get("data") or []:
        ts = _epoch(o.get("t"))
        if ts is None:
            continue
        # CO-OPS wind english units are already in knots (same as windmap.html).
        out.append(_reading(st, ts, o.get("s"), o.get("g"), o.get("d")))
    return out


# ---- Open-Meteo (17 cove points, one request) ------------------------------
def _cove_meta(c):
    return {"id": c["id"], "kind": "cove", "name": c["name"],
            "lat": c["lat"], "lng": c["lng"], "src": "openmeteo"}


async def fetch_coves(client, latest=True):
    params = {
        "latitude": ",".join(f"{c['lat']:.4f}" for c in COVES),
        "longitude": ",".join(f"{c['lng']:.4f}" for c in COVES),
        "wind_speed_unit": "kn", "timezone": "GMT",
    }
    if latest:
        params["current"] = "wind_speed_10m,wind_gusts_10m,wind_direction_10m"
    else:
        params["hourly"] = "wind_speed_10m,wind_gusts_10m,wind_direction_10m"
        params["past_hours"] = str(RETENTION_HOURS)
        params["forecast_hours"] = "1"
    r = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
    r.raise_for_status()
    j = r.json()
    arr = j if isinstance(j, list) else [j]
    now = time.time()
    out = []
    for i, c in enumerate(COVES):
        if i >= len(arr):
            break
        meta, block = _cove_meta(c), arr[i]
        if latest:
            cur = block.get("current") or {}
            ts = _epoch(cur.get("time"))
            if ts is None:
                continue
            out.append(_reading(meta, ts, cur.get("wind_speed_10m"),
                                cur.get("wind_gusts_10m"), cur.get("wind_direction_10m")))
        else:
            h = block.get("hourly") or {}
            times = h.get("time") or []
            sp, gu, di = (h.get("wind_speed_10m"), h.get("wind_gusts_10m"),
                          h.get("wind_direction_10m"))
            for k, tstr in enumerate(times):
                ts = _epoch(tstr)
                if ts is None or ts > now:   # keep history only, not the forecast tail
                    continue
                out.append(_reading(meta, ts, _at(sp, k), _at(gu, k), _at(di, k)))
    return out


# ---- Synoptic (dynamic PWS / mesonet layer) --------------------------------
_SYNOPTIC_BASE = {
    "token": SYNOPTIC_TOKEN,
    "bbox": "{minLng},{minLat},{maxLng},{maxLat}".format(**COUNTY_BBOX),
    "vars": "wind_speed,wind_gust,wind_direction",
    "units": "speed|kts",
    "status": "active",
}
_KNOWN_IDS = {s["id"] for s in OFFICIAL_STATIONS}


def _pws_meta(s):
    return {"id": s.get("STID"), "kind": "pws", "name": s.get("NAME") or s.get("STID"),
            "lat": _num(s.get("LATITUDE")), "lng": _num(s.get("LONGITUDE")),
            "src": "synoptic"}


async def fetch_synoptic_latest(client):
    params = dict(_SYNOPTIC_BASE, within="120")
    r = await client.get("https://api.synopticdata.com/v2/stations/latest", params=params)
    r.raise_for_status()
    out = []
    for s in (r.json() or {}).get("STATION") or []:
        stid = s.get("STID")
        if not stid or stid in _KNOWN_IDS:   # dedupe vs the official layer
            continue
        o = s.get("OBSERVATIONS") or {}
        spd, gst, dr = (o.get("wind_speed_value_1"), o.get("wind_gust_value_1"),
                        o.get("wind_direction_value_1"))
        if not spd:
            continue
        ts = _epoch(spd.get("date_time"))
        if ts is None:
            continue
        out.append(_reading(_pws_meta(s), ts, spd.get("value"),
                            gst.get("value") if gst else None,
                            dr.get("value") if dr else None))
    return out


async def fetch_synoptic_range(client):
    params = dict(_SYNOPTIC_BASE, recent=str(RETENTION_HOURS * 60))   # minutes
    r = await client.get(
        "https://api.synopticdata.com/v2/stations/timeseries", params=params)
    r.raise_for_status()
    out = []
    for s in (r.json() or {}).get("STATION") or []:
        stid = s.get("STID")
        if not stid or stid in _KNOWN_IDS:
            continue
        o = s.get("OBSERVATIONS") or {}
        times = o.get("date_time") or []
        sp, gu, di = (o.get("wind_speed_set_1"), o.get("wind_gust_set_1"),
                      o.get("wind_direction_set_1"))
        meta = _pws_meta(s)
        for k, tstr in enumerate(times):
            if _at(sp, k) is None:
                continue
            ts = _epoch(tstr)
            if ts is None:
                continue
            out.append(_reading(meta, ts, _at(sp, k), _at(gu, k), _at(di, k)))
    return out
