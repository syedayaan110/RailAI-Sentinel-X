"""HTTP routes and quota reservations for on-demand train lookups."""

import hashlib
import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Response

from .arrival import annotate, scorecard
from .live_store import storage_mode, transaction
from .passenger import next_prediction
from .railradar import NameQuery, Query, fetch_names, fetch_trip
from .railradar import Trip as Trip

router = APIRouter(prefix="/live", tags=["Train tracker"])
IST = timezone(timedelta(hours=5, minutes=30))
CACHE_SECONDS = 300
REQUEST_LIMIT = 480


@router.get("/storage")
def storage_health(response: Response):
    """Verify storage across separate transactions without querying the provider."""
    response.headers["Cache-Control"] = "private, no-store"
    with transaction() as state:
        if state.get("schema") is None:
            state.put("schema", 1)
    with transaction() as state:
        if state.get("schema") != 1:
            raise HTTPException(503, "Tracking state unavailable.")
    return {"storage": storage_mode(), "verified": True}


@router.get("/config")
def configuration():
    return {
        "configured": bool(os.getenv("RAILRADAR_API_KEY", "").strip()),
        "storage": storage_mode(),
        "refresh_seconds": CACHE_SECONDS,
    }


def reserve(cache: str) -> dict | None:
    with transaction() as state:
        result = state.get(cache)
        # An undated request shares the dated snapshot, including its geometry.
        if result and "run_key" in result:
            result = state.get(result["run_key"])
        if result:
            if "error" in result:
                raise HTTPException(*result["error"])
            return {**result, "cached": True}
        hits = [t for t in state.get("requests", []) if state.now - t < 31 * 86400]
        if len(hits) >= REQUEST_LIMIT or sum(state.now - t < 60 for t in hits) >= 20:
            raise HTTPException(429, "Tracking budget reached. Try again later.")
        state.put("requests", hits + [state.now])
        state.put(cache, {"error": [409, "Already checking this train. Retry shortly."]}, 45)
    return None


@router.post("/names")
def train_names(query: NameQuery, response: Response):
    """Resolve a submitted name with the same request budget as a live report."""
    response.headers["Cache-Control"] = "private, no-store"
    token = os.getenv("RAILRADAR_API_KEY", "").strip()
    if not token:
        raise HTTPException(503, "Train directory is offline. Try a train number.")
    name = " ".join(query.name.split()).casefold()
    cache = "names:" + hashlib.sha256(name.encode()).hexdigest()
    cached = reserve(cache)
    if cached:
        return cached
    try:
        matches = fetch_names(name, token)
    except HTTPException as exc:
        with transaction() as state:
            state.put(cache, {"error": [exc.status_code, exc.detail]}, 60)
        raise
    result = {"matches": matches, "cached": False}
    with transaction() as state:
        state.put(cache, result, 3600 if matches else 300)
    return result


@router.get("/accuracy")
def accuracy(response: Response):
    """Observed arrival errors only. No train queries, credentials or location history."""
    response.headers["Cache-Control"] = "private, no-store"
    with transaction() as state:
        return scorecard(state.get("model"))


@router.post("/track")
def track(query: Query, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    token = os.getenv("RAILRADAR_API_KEY", "").strip()
    if not token:
        raise HTTPException(503, "Live service needs a server-side RailRadar API key.")
    if query.start and abs((datetime.now(IST).date() - query.start).days) > 30:
        raise HTTPException(422, "Choose a departure date within 30 days of today.")
    cache = f"trip:{query.number}:{query.start}"
    cached = reserve(cache)
    if cached:
        # A report near the freshness cutoff can expire during the five minute cache.
        report = cached["trip"]
        updated = report.get("lastUpdatedAt")
        now = datetime.now(IST)
        if updated and (now - datetime.fromisoformat(updated)).total_seconds() > 900:
            cached["learning"]["fresh"] = False
            cached["arrival_model"] = None
            for stop in report["route"]:
                stop["forecast"] = None
        elif (
            cached.get("arrival_model")
            and datetime.fromisoformat(cached["arrival_model"]["eta"]) <= now
        ):
            cached["arrival_model"] = None
        return cached
    try:
        trip = fetch_trip(query, token)
    except HTTPException as exc:
        with transaction() as state:
            state.put(cache, {"error": [exc.status_code, exc.detail]}, 30)
        raise
    with transaction() as state:
        now = datetime.now(IST)
        learning = annotate(state, trip, now)
        result = {
            "trip": trip.model_dump(mode="json"),
            "learning": learning,
            "arrival_model": next_prediction(trip, learning["fresh"]),
            "fetched": now.isoformat(),
            "cached": False,
        }
        dated_cache = f"trip:{query.number}:{trip.startDate}"
        state.put(dated_cache, result, CACHE_SECONDS)
        if dated_cache != cache:
            state.put(cache, {"run_key": dated_cache}, CACHE_SECONDS)
        return result
