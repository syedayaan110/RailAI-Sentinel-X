"""RailRadar v1 adapter. One user-initiated lookup, including the map and halts."""

import os
from datetime import date, datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, ValidationError

from .arrival import annotate
from .live_store import storage_mode, transaction
from .passenger import next_prediction

router = APIRouter(prefix="/api/live", tags=["Train tracker"])
IST = timezone(timedelta(hours=5, minutes=30))
CACHE_SECONDS = 300
REQUEST_LIMIT = 480


class Query(BaseModel, extra="forbid"):
    number: str = Field(pattern=r"^[0-9]{5,6}$")
    start: date | None = None


class Coordinates(BaseModel):
    lat: FiniteFloat = Field(ge=-90, le=90)
    lng: FiniteFloat = Field(ge=-180, le=180)


class Location(BaseModel):
    stationCode: str
    stationName: str | None = None
    status: str
    coordinates: Coordinates | None = None
    speedKmh: FiniteFloat | None = None
    delayMinutes: int | None = None
    distanceFromOriginKm: FiniteFloat | None = None


class Halt(BaseModel):
    sequence: FiniteFloat
    stationCode: str
    stationName: str
    isHalt: bool
    status: str
    scheduledArrival: AwareDatetime | None = None
    scheduledDeparture: AwareDatetime | None = None
    actualArrival: AwareDatetime | None = None
    actualDeparture: AwareDatetime | None = None
    provenance: str | None = None
    platform: str | None = None
    distance: FiniteFloat | None = None
    lat: FiniteFloat | None = None
    lng: FiniteFloat | None = None
    forecast: dict | None = None


class Geometry(BaseModel):
    coordinates: list[tuple[FiniteFloat, FiniteFloat]] | None = None


class Notice(BaseModel):
    message: str


class Trip(BaseModel):
    trainNumber: str
    trainName: str
    startDate: date
    lastUpdatedAt: AwareDatetime | None = None
    status: str
    isLive: bool
    trackingMode: str
    delayMinutes: int | None = None
    currentLocation: Location | None = None
    route: list[Halt]
    geometry: Geometry | None = None
    exceptions: list[Notice] | None = None


def fetch_trip(query, token):
    params = {"includeCoordinates": "true", "geometry": "true", "format": "coordinates"}
    if query.start:
        params["date"] = query.start.isoformat()
    try:
        response = httpx.get(
            f"https://api.railradar.in/v1/trains/{query.number}/live",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        errors = {
            400: (422, "Check the train number and departure date."),
            401: (503, "RailRadar credentials need attention."),
            403: (403, "RailRadar did not allow this lookup. Check the date and plan."),
            404: (404, "Train not found. Check the train number."),
            422: (422, "This train does not run on that departure date."),
            429: (429, "RailRadar request limit reached. Try again later."),
        }
        if response.status_code in errors:
            raise HTTPException(*errors[response.status_code])
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict) or body.get("success") is not True:
            raise ValueError
        trip = Trip.model_validate(body.get("data"))
        if trip.trainNumber != query.number or (query.start and trip.startDate != query.start):
            raise ValueError
        trip.route.sort(key=lambda stop: stop.sequence)
        for stop in trip.route:
            stop.forecast = None
        return trip
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "RailRadar timed out. Try again shortly.") from exc
    except (httpx.HTTPError, ValueError, ValidationError) as exc:
        raise HTTPException(502, "No usable report from RailRadar. Try again later.") from exc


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
        state.put(cache, result, CACHE_SECONDS)
        dated_cache = f"trip:{query.number}:{trip.startDate}"
        if dated_cache != cache:
            state.put(dated_cache, result, CACHE_SECONDS)
        return result
