"""Small portable next-halt model and historical summaries for passenger searches."""

import base64
import json
import zlib
from datetime import date, timedelta
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v7", tags=["Passenger information"])
BUNDLE = Path(__file__).parent / "bundle"
SOURCE = "https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs"
REV = "d131017ee61b65681a1908025b93813169e8fb8f"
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
    return json.loads((BUNDLE / "stations.json").read_text())


@lru_cache(maxsize=1)
def trained():
    try:
        return json.loads((BUNDLE / "model.json").read_text())
    except (OSError, ValueError) as e:
        raise HTTPException(503, "Forecast model unavailable") from e


def gain(x):
    m = trained()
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
    change = gain(values)
    pred = leg.departure_delay + change
    r = trained()["radius"]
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
        model=trained()["name"],
        version=trained()["version"],
    )


def next_prediction(trip, fresh):
    if not fresh or trip.status != "running" or trip.exceptions:
        return None
    halts = [h for h in trip.route if h.isHalt]
    i = next((j for j, h in enumerate(halts) if h.status == "upcoming"), None)
    if not i:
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
        "earliest": times[1].isoformat(),
        "latest": times[2].isoformat(),
    }


@router.get("/model")
def model_card():
    return {
        **{k: trained()[k] for k in ["name", "features", "version", "test", "coverage", "radius"]},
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
    stops = {
        code: {**v, "name": names().get(code, code)}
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


@router.get("/platform")
def platform(train: Train, station: Code):
    s = history(train, station)["stops"][station.upper()]
    n = s["pf_count"]
    return dict(
        observations=n,
        ranked=[dict(platform=k, share=round(v / n, 4), count=v) for k, v in s["platforms"].items()]
        if n >= 20
        else [],
        last=s["last"],
        status="Historical frequencies only. Confirm with station staff.",
    )


@router.get("/halt")
def halt(train: Train, station: Code, elapsed: float = Query(ge=0, le=480)):
    s = history(train, station)["stops"][station.upper()]
    samples = sorted(
        int(k) - elapsed for k, v in s["dwell"].items() if int(k) > elapsed for _ in range(v)
    )
    n = len(samples)
    if n < 15:
        return {"remaining": None, "count": n, "message": "Insufficient longer scheduled stops"}
    return {
        "count": n,
        "remaining": [round(samples[int((n - 1) * p)], 2) for p in [0.1, 0.5, 0.9]],
        "resume_2min": round(sum(x <= 2 for x in samples) / n, 3),
        "scope": "Conditional on a longer scheduled halt, minutes",
    }


@router.get("/search")
def search(q: str = Query("", max_length=80), destination: str = Query("", max_length=36)):
    q = q.strip().lower()
    destination = destination.strip().lower()
    rows = []
    for no, t in archives().items():
        stops = sorted(t["stops"], key=lambda k: t["stops"][k]["seq"])
        labels = [(code + " " + names().get(code, "")).lower() for code in stops]
        start = next((i for i, s in enumerate(labels) if q in s), None)
        if destination and not any(
            destination in s for s in labels[0 if start is None else start + 1 :]
        ):
            continue
        score = (
            3
            if no.startswith(q)
            else 2
            if q in t["name"].lower()
            else 1
            if start is not None
            else SequenceMatcher(None, q, t["name"].lower()).ratio()
        )
        if score < 0.55 or (q.isdigit() and score < 3):
            continue
        if stops:
            rows.append(
                (
                    score,
                    dict(
                        number=no,
                        name=t["name"],
                        via=stops,
                        from_name=names().get(stops[0], stops[0]),
                        to_name=names().get(stops[-1], stops[-1]),
                    ),
                )
            )
    return {
        "matches": [r for _, r in sorted(rows, key=lambda x: -x[0])[:12]],
        "source": "Historical stops only. Confirm current timetable in live search.",
    }


# Small bounded on-demand reads of pinned public historical files.
@lru_cache(maxsize=3)
def source_csv(number):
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
                if len(data) > 18_000_000:
                    raise HTTPException(413, "This service exceeds the on-demand history limit")
            if not data.startswith(b"date,train_no,"):
                raise HTTPException(502, "Source format changed")
            return data.decode("utf-8")
    except (httpx.HTTPError, UnicodeError) as exc:
        raise HTTPException(503, "History provider unavailable. Use the saved summaries.") from exc


@router.get("/records")
def records(
    train: Train, station: Code, start: date, end: date, page: int = Query(1, ge=1, le=500)
):
    import csv
    import io
    from statistics import median

    if start > end or (end - start).days > 366:
        raise HTTPException(422, "Choose up to one year in order")
    found = {}
    for r in csv.DictReader(io.StringIO(source_csv(train))):
        if (
            r["train_no"] != train
            or r["station_code"] != station.upper()
            or r["reported"] != "1"
            or r["halts_here"] != "1"
            or not start.isoformat() <= r["date"] <= end.isoformat()
        ):
            continue
        try:
            from datetime import datetime

            def dt(field):
                return datetime.strptime(r[field + "_date"] + " " + r[field], "%d %b %Y %H:%M")

            sa, aa = dt("sch_arrival"), dt("act_arrival")
            delay = round((aa - sa).total_seconds() / 60)
            if (
                not -60 <= delay <= 600
                or not abs(max(0, delay) - float(r["delay_arrival_min"])) <= 1
            ):
                continue
        except (ValueError, TypeError):
            continue
        k = (r["date"], r["seq"])
        found[k] = (
            {
                "day": r["date"],
                "scheduled": sa.strftime("%d %b %H:%M"),
                "actual": aa.strftime("%d %b %H:%M"),
                "delay": delay,
                "platform": r["platform"] or None,
            }
            if k not in found
            else None
        )
    rows = sorted([x for x in found.values() if x], key=lambda x: x["day"], reverse=True)
    return dict(
        train=train,
        station=station,
        source=SOURCE,
        revision=REV,
        page=page,
        total=len(rows),
        median=median(x["delay"] for x in rows) if rows else None,
        items=rows[(page - 1) * 20 : page * 20],
    )
