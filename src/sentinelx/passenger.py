"""Small portable next-halt model and historical summaries for passenger searches."""

import base64
import csv
import io
import json
import logging
import math
import zlib
from bisect import bisect_right
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from statistics import median
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v7", tags=["Passenger information"])
BUNDLE = Path(__file__).parent / "bundle"
SOURCE = "https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs"
REV = "d131017ee61b65681a1908025b93813169e8fb8f"
FEATURE_ORDER = ["prev_dep", "travel", "segment", "hour", "weekday", "month"]
MODEL_FIELDS = ("name", "features", "version", "test", "coverage", "radius")
PAGE_SIZE = 20
MAX_ARCHIVE_BYTES = 18_000_000
VISIT_FIELDS = frozenset(
    "date train_no station_code reported halts_here sch_arrival_date sch_arrival "
    "act_arrival_date act_arrival delay_arrival_min seq platform".split()
)
Train = Annotated[str, Query(pattern=r"^[0-9]{5,6}$")]
Code = Annotated[str, Query(pattern="^[A-Za-z0-9]{1,10}$")]


@lru_cache(maxsize=1)
def archives():
    try:
        return json.loads(zlib.decompress(base64.b64decode((BUNDLE / "history.b64").read_bytes())))
    except (OSError, ValueError, zlib.error) as e:
        raise HTTPException(503, "Historical summaries unavailable") from e


@lru_cache(maxsize=1)
def names():
    try:
        return json.loads((BUNDLE / "stations.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise HTTPException(503, "Station directory unavailable") from e


def _validate_estimator(model: dict) -> None:
    """Check every branch, including paths the saved prediction probes never visit."""
    if model["features"] != FEATURE_ORDER or not model["checks"]:
        raise ValueError("Unexpected model schema")
    if not math.isfinite(model["radius"]) or model["radius"] < 0:
        raise ValueError("Invalid interval")
    weights = model.get("weights", [])
    pending = list(model.get("trees", []))
    if not (weights or pending) or not math.isfinite(model.get("bias", 0)):
        raise ValueError("Missing estimator")
    if weights and (len(weights) != len(FEATURE_ORDER) or not all(map(math.isfinite, weights))):
        raise ValueError("Invalid coefficients")
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            feature, threshold, left, right = node
            if type(feature) is not int or not 0 <= feature < len(FEATURE_ORDER):
                raise ValueError("Unknown feature")
            if not math.isfinite(threshold):
                raise ValueError("Invalid threshold")
            pending.extend([left, right])
        elif not math.isfinite(node):
            raise ValueError("Invalid leaf")


@lru_cache(maxsize=1)
def trained():
    try:
        model = json.loads((BUNDLE / "model.json").read_text(encoding="utf-8"))
        # Verify the exported estimator once before serving or caching it.
        if not isinstance(model, dict) or not all(key in model for key in MODEL_FIELDS):
            raise ValueError("Incomplete model card")
        _validate_estimator(model)
        for values, expected in model["checks"]:
            if len(values) != len(FEATURE_ORDER) or not math.isclose(
                _score(model, values), expected, rel_tol=0, abs_tol=1e-5
            ):
                raise ValueError("Prediction check failed")
        return model
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError) as e:
        logger.warning("Forecast export rejected (%s)", type(e).__name__)
        raise HTTPException(503, "Forecast model unavailable") from e


def gain(x: list[float]) -> float:
    return _score(trained(), x)


def _score(m: dict, x: list[float]) -> float:
    total = m.get("bias", 0)
    for node in m.get("trees", []):
        while isinstance(node, list):
            node = node[2] if x[node[0]] <= node[1] else node[3]
        total += node
    return total + sum(w * v for w, v in zip(m.get("weights", []), x))


class Leg(BaseModel, extra="forbid", allow_inf_nan=False):
    departure_delay: float = Field(ge=-60, le=600)
    scheduled_minutes: float = Field(ge=2, le=600)
    distance_km: float = Field(ge=0.5, le=900)
    departure_hour_ist: int = Field(ge=0, le=23)
    origin_date: date


@router.post("/arrival")
def forecast(leg: Leg):
    if leg.distance_km / leg.scheduled_minutes >= 4.5:
        raise HTTPException(422, "Segment outside model speed range")
    values = [
        leg.departure_delay,
        leg.scheduled_minutes,
        leg.distance_km,
        leg.departure_hour_ist,
        leg.origin_date.weekday(),
        leg.origin_date.month,
    ]
    model = trained()
    change = _score(model, values)
    pred = leg.departure_delay + change
    r = model["radius"]
    return dict(
        delay_min=round(pred, 1),
        low=round(pred - r, 1),
        high=round(pred + r, 1),
        change_min=round(change, 1),
        recovery="May recover time"
        if change <= -5
        else "May lose time"
        if change >= 5
        else "Similar delay expected",
        model=model["name"],
        version=model["version"],
    )


def next_prediction(trip, fresh):
    if not fresh or trip.status != "running" or trip.exceptions:
        return None
    halts = [h for h in trip.route if h.isHalt]
    i = next((j for j, h in enumerate(halts) if h.status == "upcoming"), None)
    if i is None or i == 0:
        return None
    a, b = halts[i - 1 : i + 1]
    if (
        a.provenance != "observed"
        or a.status != "departed"
        or not (a.scheduledDeparture and a.actualDeparture and b.scheduledArrival)
    ):
        return None
    if a.distance is None or b.distance is None or a.actualDeparture > trip.lastUpdatedAt:
        return None
    try:
        result = forecast(
            Leg(
                departure_delay=(a.actualDeparture - a.scheduledDeparture).total_seconds() / 60,
                scheduled_minutes=(b.scheduledArrival - a.scheduledDeparture).total_seconds() / 60,
                distance_km=b.distance - a.distance,
                departure_hour_ist=a.scheduledDeparture.astimezone(ZoneInfo("Asia/Kolkata")).hour,
                origin_date=trip.startDate,
            )
        )
    except (ValueError, HTTPException):
        return None
    times = [
        b.scheduledArrival + timedelta(minutes=result[k]) for k in ("delay_min", "low", "high")
    ]
    if times[0] <= trip.lastUpdatedAt:
        return None
    return {
        **result,
        "previous": a.stationCode,
        "next": b.stationCode,
        "eta": times[0].isoformat(),
        "earliest": max(a.actualDeparture, times[1]).isoformat(),
        "latest": times[2].isoformat(),
    }


@router.get("/model")
def model_card():
    model = trained()
    return {
        **{k: model[k] for k in MODEL_FIELDS},
        "size": 185240,
        "platform_accuracy": 0.88894,
        "halt_mae": 1.85124,
        "scope": "Next scheduled halt after a reported departure. India, selected services.",
        "source": SOURCE,
        "revision": REV,
        "trains": len(archives()),
    }


@router.get("/history")
def history(train: Train, station: Code | None = None):
    item = archives().get(train)
    if not item:
        raise HTTPException(
            404, "No archived summary for this train. Live lookup remains available."
        )
    directory = names()
    stops = {
        code: {**v, "name": directory.get(code, code), "platform_signal": platform_signal(v)}
        for code, v in item["stops"].items()
        if not station or station.upper() == code
    }
    if not stops:
        raise HTTPException(404, "No stop history at this station.")
    return {
        **item,
        "stops": stops,
        "source": SOURCE,
        "train": train,
        "revision": REV,
        "stat_fields": ["count", "mean", "median", "max", "pct_within_5", "p90"],
        "record_fields": [
            "origin_day",
            "scheduled_arrival",
            "arrival",
            "scheduled_departure",
            "departure",
            "delay",
            "dwell",
            "platform",
        ],
        "units": "Minutes relative to origin-day midnight IST. Windows end on last train record.",
    }


@router.get("/station")
def station_history(station: Code, previous: Code | None = None):
    code = station.upper()
    rows = []
    for no, t in archives().items():
        s = t["stops"].get(code)
        if s and (not previous or previous.upper() == s["prev"]):
            rows.append(
                dict(
                    train=no,
                    name=t["name"],
                    window=s["windows"]["all"],
                    end=s["last"],
                    segment=s["segment"] if previous else None,
                )
            )
    return {
        "station": code,
        "name": names().get(code),
        "trains": rows,
        "source": SOURCE,
        "incidents": [],
        "cause": "Unknown. No verified incident register connected.",
    }


def platform_signal(stop: dict) -> dict:
    """Conservative historical summary. Withhold a favorite for sparse or divided records."""
    n = stop["pf_count"]
    ranked = sorted(stop["platforms"].items(), key=lambda item: (-item[1], item[0]))
    if n < 20 or not ranked:
        return {"status": "limited", "favorite": None}
    key, count = ranked[0]
    # Wilson lower bound on the recorded fraction, not a probability for a future trip.
    share = count / n
    z = 1.96
    low = (share + z * z / (2 * n) - z * math.sqrt((share * (1 - share) + z * z / (4 * n)) / n)) / (
        1 + z * z / n
    )
    return {
        "status": "consistent" if low > 0.5 else "mixed",
        "favorite": key if low > 0.5 else None,
        "lower_bound": round(low, 4),
    }


@router.get("/platform")
def platform(train: Train, station: Code):
    s = history(train, station)["stops"][station.upper()]
    n = s["pf_count"]
    return dict(
        observations=n,
        signal=s["platform_signal"],
        ranked=[
            dict(platform=k, share=round(v / n, 4), count=v)
            for k, v in sorted(s["platforms"].items(), key=lambda item: (-item[1], item[0]))
        ]
        if n >= 20
        else [],
        last=s["last"],
        status="Historical frequencies only. Confirm with station staff.",
    )


@router.get("/halt")
def halt(train: Train, station: Code, elapsed: float = Query(ge=0, le=480)):
    s = history(train, station)["stops"][station.upper()]
    # Select weighted order statistics directly from the histogram. A frequent
    # duration must not allocate one Python float per archived journey.
    bins = sorted(
        (int(k) - elapsed, v) for k, v in s["dwell"].items() if int(k) > elapsed and v > 0
    )
    totals = list(accumulate(v for _, v in bins))
    n = totals[-1] if totals else 0
    if n < 15:
        return {"remaining": None, "count": n, "message": "Insufficient longer scheduled stops"}
    return {
        "count": n,
        "remaining": [
            round(bins[bisect_right(totals, int((n - 1) * p))][0], 2) for p in (0.1, 0.5, 0.9)
        ],
        "resume_2min": round(sum(v for x, v in bins if x <= 2) / n, 3),
        "scope": "Conditional on a longer scheduled halt, minutes",
    }


@lru_cache(maxsize=1)
def _search_index():
    """Build route order and searchable labels once per immutable archive."""
    directory = names()
    index = []
    for number, train in archives().items():
        stations = train["stops"]
        stops = tuple(sorted(stations, key=lambda code: stations[code]["seq"]))
        if not stops:
            continue
        labels = tuple((code + " " + directory.get(code, "")).lower() for code in stops)
        index.append((number, train["name"], train["name"].lower(), stops, labels))
    return tuple(index)


@lru_cache(maxsize=1)
def _station_labels() -> dict[str, str]:
    return {
        code: label
        for _, _, _, stops, labels in _search_index()
        for code, label in zip(stops, labels, strict=True)
    }


def _station_matches(query: str) -> set[str]:
    labels = _station_labels()
    if query.upper() in labels:
        return {query.upper()}
    return {code for code, label in labels.items() if query in label}


@router.get("/search")
def search(
    q: str = Query("", max_length=80),
    destination: str = Query("", max_length=36),
    route_only: bool = False,
):
    q = " ".join(q.lower().split())
    destination = " ".join(destination.lower().split())
    numeric = q.isdigit()
    origins = _station_matches(q) if destination and q and not numeric else set()
    targets = _station_matches(destination) if destination else set()
    rows = []
    services = _search_index() if not route_only or (origins and targets) else ()
    for no, title, key, stops, labels in services:
        if numeric and not no.startswith(q):
            continue
        segment = None
        if destination:
            # A station in the train's title may be a terminus missing from the archive.
            # Require two sequenced stops when the input identifies an origin.
            start = (
                next((i for i, code in enumerate(stops) if code in origins), -1) if origins else -1
            )
            if origins and start < 0:
                continue
            end = next((i for i in range(start + 1, len(stops)) if stops[i] in targets), -1)
            if end < 0:
                continue
            if start >= 0:
                segment = (stops[start], stops[end])
        if no.startswith(q):
            score = 3.0
        elif segment:
            score = 1.0
        elif q in key:
            score = 2.0
        elif not destination and any(q in label for label in labels):
            score = 1.0
        else:
            score = SequenceMatcher(None, q, key).ratio()
        if score >= 0.55:
            rows.append((score, no, title, stops, segment))
    directory = names()
    return {
        "matches": [
            {
                "number": no,
                "name": title,
                "via": list(stops),
                "from_name": directory.get(stops[0], stops[0]),
                "to_name": directory.get(stops[-1], stops[-1]),
                **({"segment": list(segment)} if segment else {}),
            }
            for _, no, title, stops, segment in sorted(rows, key=lambda row: -row[0])[:12]
        ],
        "source": "Historical stops only. Confirm current timetable in live search.",
    }


# Small bounded on-demand reads of pinned public historical files.
@lru_cache(maxsize=3)
def source_csv(number: str) -> str:
    import httpx

    folder = "trains" if number[0] < "5" else "trains_1"
    address = f"https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs/resolve/{REV}/{folder}/{number}.csv"
    try:
        with httpx.stream("GET", address, follow_redirects=True, timeout=12) as r:
            if r.status_code == 404:
                raise HTTPException(404, "No archived train file")
            r.raise_for_status()
            data = bytearray()
            for chunk in r.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_ARCHIVE_BYTES:
                    raise HTTPException(413, "This service exceeds the on-demand history limit")
            source = data.decode("utf-8-sig")
            _visit_reader(source)  # Reject invalid headers before populating the download cache.
            return source
    except (UnicodeError, csv.Error) as exc:
        raise HTTPException(502, "Source format changed") from exc
    except httpx.HTTPError as exc:
        logger.warning("Archive fetch failed (%s)", type(exc).__name__)
        raise HTTPException(503, "History provider unavailable. Use the saved summaries.") from exc


def _visit_reader(source: str) -> csv.DictReader:
    reader = csv.DictReader(io.StringIO(source, newline=""), strict=True)
    fields = reader.fieldnames or []
    if len(set(fields)) != len(fields) or not VISIT_FIELDS.issubset(fields):
        raise HTTPException(502, "Source format changed")
    return reader


def _visits(source: str, train: str, station: str, start: date, end: date) -> Iterator[dict]:
    lower, upper = start.isoformat(), end.isoformat()
    code = station.upper()
    try:
        for row in _visit_reader(source):
            if None in row or None in row.values():
                raise HTTPException(502, "Source format changed")
            if (
                row["train_no"] == train
                and row["station_code"] == code
                and row["reported"] == "1"
                and row["halts_here"] == "1"
                and row["seq"].strip()
                and lower <= row["date"] <= upper
            ):
                yield row
    except csv.Error as exc:
        raise HTTPException(502, "Source format changed") from exc


def _arrival_time(row: dict[str, str], field: str) -> datetime:
    return datetime.strptime(f"{row[field + '_date']} {row[field]}", "%d %b %Y %H:%M")


def _observation(row: dict[str, str]) -> dict | None:
    try:
        date.fromisoformat(row["date"])
        scheduled = _arrival_time(row, "sch_arrival")
        actual = _arrival_time(row, "act_arrival")
        reported = float(row["delay_arrival_min"])
    except ValueError:
        return None
    delay = round((actual - scheduled).total_seconds() / 60)
    if not -60 <= delay <= 600 or not math.isclose(max(0, delay), reported, rel_tol=0, abs_tol=1):
        return None
    return {
        "day": row["date"],
        "scheduled": scheduled.strftime("%d %b %H:%M"),
        "actual": actual.strftime("%d %b %H:%M"),
        "delay": delay,
        "platform": row["platform"] or None,
    }


# Only the last public selection is retained. Include the source itself so a
# changed download or a different train can never reuse an earlier median.
@lru_cache(maxsize=1)
def _selection(
    source: str, train: str, station: str, start: date, end: date
) -> tuple[list[dict], float | None]:
    found: dict[tuple[str, str], dict | None] = {}
    for row in _visits(source, train, station, start, end):
        key = row["date"], row["seq"]
        # Match training: never choose an arbitrary row for an ambiguous visit.
        found[key] = None if key in found else _observation(row)

    rows = sorted((item for item in found.values() if item), key=lambda x: x["day"], reverse=True)
    return rows, median(x["delay"] for x in rows) if rows else None


@router.get("/records")
def records(
    train: Train, station: Code, start: date, end: date, page: int = Query(1, ge=1, le=500)
):
    if start > end or (end - start).days > 366:
        raise HTTPException(422, "Choose dates in order, up to 366 days apart")
    rows, midpoint = _selection(source_csv(train), train, station.upper(), start, end)
    offset = (page - 1) * PAGE_SIZE
    return dict(
        train=train,
        station=station,
        source=SOURCE,
        revision=REV,
        page=page,
        total=len(rows),
        median=midpoint,
        items=[row.copy() for row in rows[offset : offset + PAGE_SIZE]],
    )
