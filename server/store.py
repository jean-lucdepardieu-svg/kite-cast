"""SQLite storage for rolling 24-hour wind history.

One row per (spot, observation-time). Timestamps are epoch seconds (UTC). Spot metadata
(name/kind/lat/lng) rides along on each row, so the set of known spots — including the
dynamic Synoptic PWS stations — is simply the distinct spot_ids still inside the window;
no separate spots table to keep in sync.
"""
import os
import sqlite3
import threading
import time

from config import RETENTION_HOURS

DB_PATH = os.path.join(os.path.dirname(__file__), "history.db")

_lock = threading.Lock()
_conn = None


def _connect():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL;")
        _conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS readings (
                spot_id  TEXT    NOT NULL,
                kind     TEXT,
                name     TEXT,
                lat      REAL,
                lng      REAL,
                src      TEXT,
                obs_ts   INTEGER NOT NULL,
                speed_kn REAL,
                gust_kn  REAL,
                dir_deg  REAL,
                PRIMARY KEY (spot_id, obs_ts)
            );
            CREATE INDEX IF NOT EXISTS idx_readings_spot_ts
                ON readings (spot_id, obs_ts);
            """
        )
        _conn.commit()
    return _conn


def init():
    with _lock:
        _connect()


def _retention_cutoff():
    return int(time.time()) - RETENTION_HOURS * 3600


def upsert_reading(r):
    """Insert/replace one reading. ``r`` is a dict with keys matching the columns.

    Re-inserting the same (spot_id, obs_ts) just refreshes the row, so polling faster than
    a source updates never creates duplicate points.
    """
    with _lock:
        conn = _connect()
        conn.execute(
            """
            INSERT OR REPLACE INTO readings
                (spot_id, kind, name, lat, lng, src, obs_ts, speed_kn, gust_kn, dir_deg)
            VALUES (:spot_id, :kind, :name, :lat, :lng, :src, :obs_ts,
                    :speed_kn, :gust_kn, :dir_deg)
            """,
            {
                "spot_id": r["spot_id"],
                "kind": r.get("kind"),
                "name": r.get("name"),
                "lat": r.get("lat"),
                "lng": r.get("lng"),
                "src": r.get("src"),
                "obs_ts": int(r["obs_ts"]),
                "speed_kn": r.get("speed_kn"),
                "gust_kn": r.get("gust_kn"),
                "dir_deg": r.get("dir_deg"),
            },
        )
        conn.commit()


def upsert_many(rows):
    for r in rows:
        upsert_reading(r)


def history(spot_id):
    """Last 24h for one spot, oldest -> newest, plus its current metadata."""
    with _lock:
        conn = _connect()
        cur = conn.execute(
            """
            SELECT obs_ts, speed_kn, gust_kn, dir_deg, kind, name, lat, lng
            FROM readings
            WHERE spot_id = ? AND obs_ts >= ?
            ORDER BY obs_ts ASC
            """,
            (spot_id, _retention_cutoff()),
        )
        rows = cur.fetchall()
    readings = [
        {
            "ts": r["obs_ts"],
            "speed_kn": r["speed_kn"],
            "gust_kn": r["gust_kn"],
            "dir_deg": r["dir_deg"],
        }
        for r in rows
    ]
    meta = rows[-1] if rows else None
    return {
        "spot": spot_id,
        "name": meta["name"] if meta else None,
        "kind": meta["kind"] if meta else None,
        "readings": readings,
    }


def spots():
    """All spots with in-window data: id, kind, name, coords, point count, last ts."""
    with _lock:
        conn = _connect()
        cur = conn.execute(
            """
            SELECT spot_id,
                   COUNT(*)      AS n,
                   MAX(obs_ts)   AS last_ts
            FROM readings
            WHERE obs_ts >= ?
            GROUP BY spot_id
            ORDER BY spot_id
            """,
            (_retention_cutoff(),),
        )
        agg = cur.fetchall()
        out = []
        for a in agg:
            meta = conn.execute(
                "SELECT kind, name, lat, lng FROM readings "
                "WHERE spot_id = ? ORDER BY obs_ts DESC LIMIT 1",
                (a["spot_id"],),
            ).fetchone()
            out.append({
                "spot": a["spot_id"],
                "kind": meta["kind"] if meta else None,
                "name": meta["name"] if meta else None,
                "lat": meta["lat"] if meta else None,
                "lng": meta["lng"] if meta else None,
                "points": a["n"],
                "last_ts": a["last_ts"],
            })
    return out


def prune():
    """Drop everything older than the retention window. Returns rows deleted."""
    with _lock:
        conn = _connect()
        cur = conn.execute("DELETE FROM readings WHERE obs_ts < ?", (_retention_cutoff(),))
        conn.commit()
        return cur.rowcount


def vacuum():
    """Reclaim space after the midnight prune (heavier; runs once a day)."""
    with _lock:
        conn = _connect()
        conn.execute("VACUUM;")
        conn.commit()
