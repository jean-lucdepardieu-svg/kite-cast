"""KiteCast history API.

Serves the rolling 24-hour wind history that ``windmap.html`` draws as a popup sparkline,
and (optionally) the page itself so it runs same-origin.

Run:
    pip install -r requirements.txt
    uvicorn app:app --port 8000
Then open  http://localhost:8000/?key=YOUR_GOOGLE_KEY
"""
import os
from contextlib import asynccontextmanager

try:
    from zoneinfo import ZoneInfo
    _TZ = ZoneInfo("America/New_York")
except Exception:                       # pragma: no cover - fallback if tzdata missing
    _TZ = None

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import poller
import store
from config import POLL_MINUTES

PAGE_PATH = os.path.join(os.path.dirname(__file__), "..", "windmap.html")
_scheduler = AsyncIOScheduler(timezone=_TZ) if _TZ else AsyncIOScheduler()


async def _maintenance():
    """Nightly housekeeping (00:00 America/New_York): thorough prune + compact."""
    pruned = store.prune()
    store.vacuum()
    print(f"[app] midnight maintenance: pruned {pruned}, vacuumed")


@asynccontextmanager
async def lifespan(app):
    store.init()
    try:
        await poller.backfill()          # seed 24h so sparklines aren't empty at first
    except Exception as e:               # best-effort; live polling will fill in
        print(f"[app] backfill failed (continuing): {e!r}")
    _scheduler.add_job(poller.poll_once, "interval", minutes=POLL_MINUTES,
                       id="poll", max_instances=1, coalesce=True)
    _scheduler.add_job(_maintenance, "cron", hour=0, minute=0, id="maintenance")
    _scheduler.start()
    print(f"[app] started: polling every {POLL_MINUTES} min, maintenance at 00:00")
    try:
        yield
    finally:
        _scheduler.shutdown(wait=False)


app = FastAPI(title="KiteCast history", lifespan=lifespan)

# Permissive CORS so windmap.html can fetch even when opened from disk (file://).
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"],
)


@app.get("/api/history")
def get_history(spot: str = Query(..., min_length=1)):
    """Last 24h for one spot, oldest -> newest."""
    return JSONResponse(store.history(spot))


@app.get("/api/spots")
def get_spots():
    """Every spot with in-window data (debug/health)."""
    return JSONResponse({"spots": store.spots()})


@app.get("/api/health")
def health():
    return {"ok": True, "spots": len(store.spots())}


@app.get("/")
def index():
    """Serve the map same-origin (so /api/* needs no CORS hop and Maps just works)."""
    return FileResponse(PAGE_PATH, media_type="text/html")
