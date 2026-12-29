"""Opt-in, short-lived passenger reports. No passenger observation trains a model."""

import hashlib
import json
import os
import re
import secrets
from collections import Counter, defaultdict
from datetime import date, datetime
from statistics import median
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AwareDatetime, BaseModel, Field, StrictBool, StrictInt

from .live import IST
from .live_store import storage_mode, transaction

DAY = 86400
CAPACITY = 120


def private(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/api/v7/research", tags=["Passenger research"], dependencies=[Depends(private)]
)
Auth = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def capability(auth: Auth) -> str:
    if not auth or not re.fullmatch("[a-f0-9]{64}", auth.credentials):
        raise HTTPException(401, "A journey token is required.")
    return "consent:" + hashlib.sha256(auth.credentials.encode()).hexdigest()


def enabled():
    return os.getenv("RAILAI_RESEARCH_ENABLED") == "1" and storage_mode() in ("local", "shared")


def available():
    if not enabled():
        raise HTTPException(503, "Sharing unavailable. Use the on-device journal.")


@router.get("/config")
def config():
    return {"sharing": enabled(), "retention_days": 7, "session_hours": 24}


class Start(BaseModel, extra="forbid"):
    train: str = Field(pattern=r"^[0-9]{5,6}$")
    start: date
    consent: StrictBool
    automatic: StrictBool = False


class Observation(BaseModel, extra="forbid"):
    station: str = Field(pattern=r"^[A-Z0-9]{1,10}$")
    at: AwareDatetime


class Platform(Observation):
    kind: Literal["platform"]
    source: Literal["arrival", "departure", "board", "announcement", "change"]
    value: str = Field(pattern=r"^([1-9][0-9]?[A-Z]?|[A-Z][1-9][0-9]?)$")


class Delay(Observation):
    kind: Literal["delay"]
    source: Literal["passenger"]
    value: StrictInt = Field(ge=-60, le=600)


class Halt(Observation):
    kind: Literal["halt"]
    source: Literal["scheduled", "extended", "unscheduled", "unknown"]
    value: StrictInt = Field(ge=30, le=21600)


class Batch(BaseModel, extra="forbid"):
    reports: list[Annotated[Platform | Delay | Halt, Field(discriminator="kind")]] = Field(
        min_length=1, max_length=20
    )


@router.post("/start")
def start(request: Start, key: str = Depends(capability)):
    """Bind a random capability to one recently fetched real train run."""
    available()
    if not request.consent:
        raise HTTPException(422, "Opt in before sharing.")
    with transaction() as store:
        prior = store.get(key)
        payload = request.model_dump(mode="json")
        if prior:
            if prior.get("scope") != payload:
                raise HTTPException(409, "Start a new session.")
            return {"expires": prior["expires"]}
        cached = store.get(f"trip:{request.train}:{request.start}", {})
        trip = cached.get("trip", {})
        if (
            trip.get("status") != "running"
            or not trip.get("isLive")
            or trip.get("trackingMode") != "real-time"
            or not cached.get("learning", {}).get("fresh")
        ):
            raise HTTPException(409, "Refresh the running train before sharing.")
        stations = [
            s["stationCode"]
            for s in trip.get("route", [])
            if s["isHalt"] and s["status"] not in ("cancelled", "diverted")
        ]
        if not stations:
            raise HTTPException(409, "No eligible stations available.")
        limit = "research:starts"
        recent = [t for t in store.get(limit, []) if t > store.now - 3600]
        if len(recent) >= 60:
            raise HTTPException(429, "Research intake busy. Try later.")
        store.put(limit, recent + [store.now], 3600)
        expires = int(store.now + 7 * DAY)
        store.put(
            key,
            {
                "scope": payload,
                "stations": stations,
                "created": int(store.now),
                "expires": expires,
                "reports": [],
                "duplicates": 0,
            },
            7 * DAY,
        )
    return {"expires": expires}


@router.post("/report")
def report(batch: Batch, key: str = Depends(capability)):
    """Accept small retry-safe batches. Passenger claims stay separate from verified data."""
    available()
    with transaction() as store:
        session = store.get(key)
        if not session or "scope" not in session:
            raise HTTPException(403, "Start sharing first.")
        created = session["created"]
        additions = []
        records = session["reports"]
        for item in batch.reports:
            at = int(item.at.timestamp())
            if not (created - 5 <= at <= created + DAY and store.now - DAY <= at <= store.now + 60):
                raise HTTPException(422, "Observation outside the consent or sync window.")
            if item.station not in session["stations"]:
                raise HTTPException(422, "Station is outside this journey.")
            if item.kind == "halt" and not session["scope"]["automatic"]:
                raise HTTPException(403, "Automatic halt sharing is off.")
            if item.kind == "halt" and at + item.value > min(created + DAY, store.now + 5):
                raise HTTPException(422, "Only completed halts can be submitted.")
            entry = item.model_dump(exclude={"at"})
            if any(
                abs(row["at"] - at) < 120 and all(row[k] == v for k, v in entry.items())
                for row in records + additions
            ):
                continue
            additions.append({**entry, "at": at})
        if len(records) + len(additions) > CAPACITY:
            raise HTTPException(429, "End this journal. Its report capacity has been reached.")
        duplicates = len(batch.reports) - len(additions)
        session["duplicates"] += duplicates
        records.extend(additions)
        store.put(key, session, session["expires"] - store.now)
        return {
            "added": len(additions),
            "duplicates": duplicates,
            "total": len(records),
            "status": "unverified",
        }


@router.delete("/withdraw")
def withdraw(key: str = Depends(capability)):
    """Remove the session even if intake is off. Block late retries for seven days."""
    if storage_mode() not in ("local", "shared"):
        raise HTTPException(503, "Cannot reach durable storage.")
    with transaction() as store:
        if store.get(key):
            store.put(key, {"withdrawn": True}, 7 * DAY)
    return {"deleted": True}


def summarize(sessions):
    """One vote per session for each event. Never infer an official assignment."""
    groups = defaultdict(dict)
    journeys = set()
    stations = set()
    segments = set()
    types = Counter()
    days = Counter()
    duplicates = 0
    for index, s in enumerate(sessions):
        if not s.get("reports"):
            continue
        route = s["stations"]
        journey = (s["scope"]["train"], s["scope"]["start"])
        journeys.add(journey)
        duplicates += s["duplicates"]
        for item in sorted(s["reports"], key=lambda x: x["at"]):
            kind, stop = item["kind"], item["station"]
            stations.add(stop)
            pos = route.index(stop)
            if pos:
                segments.add((route[pos - 1], stop))
            types[kind] += 1
            days[datetime.fromtimestamp(item["at"], IST).date().isoformat()] += 1
            # A halt uses its start window. Platform sources have distinct meanings.
            source = item["source"] if kind == "platform" else ""
            slot = (
                item["at"] // 300
                if kind != "platform" or source not in ("arrival", "departure")
                else 0
            )
            groups[(journey, stop, kind, source, slot)][index] = item["value"]
    agreements = conflicts = 0
    halts = []
    for (_, _, kind, _, _), votes in groups.items():
        if len(votes) < 2:
            continue
        values = list(votes.values())
        match = (
            len(set(values)) == 1
            if kind == "platform"
            else max(values) - min(values) <= (60 if kind == "halt" else 5)
        )
        if match:
            agreements += 1
            if kind == "halt":
                halts.append(median(values))
        else:
            conflicts += 1
    return {
        "observations": sum(types.values()),
        "trains": len({n for n, _ in journeys}),
        "journeys": len(journeys),
        "stations": len(stations),
        "incoming_segments": len(segments),
        "duplicates": duplicates,
        "groups": len(groups),
        "agreements": agreements,
        "conflicts": conflicts,
        "single_session": len(groups) - agreements - conflicts,
        "types": dict(types),
        "days": dict(sorted(days.items())),
        "median_agreed_halt_seconds": median(halts) if halts else None,
    }


@router.get("/admin")
def admin(auth: Auth):
    expected = os.getenv("RAILAI_ADMIN_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(503, "Set a private administrator token first.")
    if not auth or not secrets.compare_digest(auth.credentials.encode(), expected.encode()):
        raise HTTPException(401, "Invalid administrator credentials.")
    with transaction() as store:
        rows = store.execute("SELECT value FROM railai_live WHERE id LIKE 'consent:%'")
        stats = summarize(json.loads(row[0]) for row in rows)
        live = store.get("model", {})
    n = live.get("count", 0)
    return {
        "storage": storage_mode(),
        "intake": enabled(),
        "passengers": stats,
        "arrival_checks": n,
        "baseline_mae": live["base_error"] / n if n else None,
        "candidate_mae": live["model_error"] / n if n else None,
    }
