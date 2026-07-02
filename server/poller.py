"""Orchestration: fan out the fetchers, store readings, keep the window rolling.

``poll_once`` runs every ~5 min (live point per spot). ``backfill`` runs once at startup to
seed a full 24h so sparklines aren't empty for hours. Both run all sources concurrently and
isolate failures per-source — one dead API never blocks the others.
"""
import asyncio
import time
from datetime import datetime, timezone

import httpx

import sources
import store
from config import OFFICIAL_STATIONS, RETENTION_HOURS

_TIMEOUT = httpx.Timeout(20.0)


def _nws_stations():
    return [s for s in OFFICIAL_STATIONS if s["src"] == "nws"]


def _coops_stations():
    return [s for s in OFFICIAL_STATIONS if s["src"] == "coops"]


async def _gather(label_tasks):
    """Run (label, coroutine) pairs concurrently; return flattened readings.

    A failing source logs and contributes nothing rather than aborting the batch.
    """
    labels = [lt[0] for lt in label_tasks]
    results = await asyncio.gather(*(lt[1] for lt in label_tasks), return_exceptions=True)
    rows = []
    for label, res in zip(labels, results):
        if isinstance(res, Exception):
            print(f"[poller] source '{label}' failed: {res!r}")
        else:
            rows.extend(res)
    return rows


async def poll_once():
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        tasks = [(f"nws:{s['id']}", sources.fetch_nws_latest(client, s)) for s in _nws_stations()]
        tasks += [(f"coops:{s['id']}", sources.fetch_coops(client, s, latest=True)) for s in _coops_stations()]
        tasks.append(("coves", sources.fetch_coves(client, latest=True)))
        tasks.append(("synoptic", sources.fetch_synoptic_latest(client)))
        rows = await _gather(tasks)

    store.upsert_many(rows)
    pruned = store.prune()
    print(f"[poller] poll_once: stored {len(rows)} readings, pruned {pruned} old")
    return len(rows)


async def backfill():
    start_iso = datetime.fromtimestamp(
        time.time() - RETENTION_HOURS * 3600, tz=timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        tasks = [(f"nws:{s['id']}", sources.fetch_nws_range(client, s, start_iso)) for s in _nws_stations()]
        tasks += [(f"coops:{s['id']}", sources.fetch_coops(client, s, latest=False)) for s in _coops_stations()]
        tasks.append(("coves", sources.fetch_coves(client, latest=False)))
        tasks.append(("synoptic", sources.fetch_synoptic_range(client)))
        rows = await _gather(tasks)

    store.upsert_many(rows)
    pruned = store.prune()
    print(f"[poller] backfill: stored {len(rows)} readings, pruned {pruned} old")
    return len(rows)
