"""RailRadar transport and validated wire types. This module never opens storage."""

import re
from datetime import date
from typing import Annotated

import httpx
from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, FiniteFloat, ValidationError, field_validator


class Query(BaseModel, extra="forbid"):
    number: str = Field(pattern=r"^[0-9]{5,6}$")
    start: date | None = None


class NameQuery(BaseModel, extra="forbid"):
    name: str = Field(min_length=3, max_length=76)

    @field_validator("name")
    @classmethod
    def train_words(cls, value: str) -> str:
        if sum(ch.isalpha() for ch in value) < 3 or re.search(
            r"[^a-zA-Z\u0900-\u097f0-9 .()'-]|[0-9]{5}", value
        ):
            raise ValueError("Enter a train name")
        return value


def fetch_names(name: str, token: str) -> list[dict[str, str]]:
    """Expose only the train labels needed to distinguish services."""
    try:
        response = httpx.get(
            "https://api.railradar.in/v1/lookup/search/trains",
            params={"q": name, "limit": 12, "lang": "en"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=7,
        )
        if response.status_code == 429:
            raise HTTPException(429, "Train directory request limit reached.")
        response.raise_for_status()
        body = response.json()
        if (
            not isinstance(body, dict)
            or body.get("success") is not True
            or not isinstance(body.get("data"), list)
        ):
            raise ValueError
        matches: dict[str, dict[str, str]] = {}
        for item in body["data"][:12]:
            if not isinstance(item, dict):
                continue
            number = str(item.get("number", ""))
            title = item.get("name")
            if (
                not re.fullmatch(r"[0-9]{5,6}", number)
                or not isinstance(title, str)
                or not title.strip()
            ):
                continue
            source = item.get("sourceName") or item.get("source")
            destination = item.get("destName") or item.get("destination") or item.get("dest")
            matches[number] = {
                "number": number,
                "name": title.strip()[:160],
                "from_name": source[:80] if isinstance(source, str) else "",
                "to_name": destination[:80] if isinstance(destination, str) else "",
            }
        return list(matches.values())
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Train directory unavailable. Try the five-digit number.") from exc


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
    lat: FiniteFloat | None = Field(default=None, ge=-90, le=90)
    lng: FiniteFloat | None = Field(default=None, ge=-180, le=180)
    forecast: dict | None = None


Latitude = Annotated[FiniteFloat, Field(ge=-90, le=90)]
Longitude = Annotated[FiniteFloat, Field(ge=-180, le=180)]


class Geometry(BaseModel):
    coordinates: list[tuple[Latitude, Longitude]] | None = Field(default=None, max_length=60000)


class Notice(BaseModel):
    message: str


class Service(BaseModel):
    """Optional timetable information from the same provider response."""

    type: str | None = Field(default=None, max_length=100)
    runDays: list[str] | None = Field(default=None, max_length=7)
    returnTrain: str | None = Field(default=None, pattern="^[0-9]{5,6}$")
    coachPosition: str | None = Field(default=None, max_length=500)


class Trip(BaseModel):
    train: Service | None = None

    @field_validator("train", mode="before")
    @classmethod
    def optional_service(cls, value: object) -> Service | None:
        if isinstance(value, Service):
            return value
        if not isinstance(value, dict):
            return None
        # Optional metadata must not prevent a valid live report from loading.
        try:
            return Service.model_validate(value)
        except ValidationError as error:
            invalid = {detail["loc"][0] for detail in error.errors() if detail["loc"]}
            return Service.model_validate({k: v for k, v in value.items() if k not in invalid})

    trainNumber: str
    trainName: str
    startDate: date
    lastUpdatedAt: AwareDatetime | None = None
    status: str
    isLive: bool
    trackingMode: str
    delayMinutes: int | None = None
    currentLocation: Location | None = None
    route: list[Halt] = Field(max_length=2000)
    geometry: Geometry | None = None
    exceptions: list[Notice] | None = None


def fetch_trip(query: Query, token: str) -> Trip:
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
