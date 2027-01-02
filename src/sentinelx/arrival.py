"""Online arrival correction. Only subsequent observed halts supply labels."""

from datetime import timedelta

import numpy as np


def _features(minutes, delay, provider):
    # A regularized intercept, forecast horizon, current lateness and source indicator.
    return [1.0, min(minutes / 120, 2), max(-1, min(delay / 60, 2)), float(provider)]


def _empty():
    return {
        "gram": (np.eye(4) * 8).tolist(),
        "rhs": [0.0] * 4,
        "count": 0,
        "base_error": 0.0,
        "model_error": 0.0,
    }


def _learn(model, saved, arrival):
    error = (arrival.timestamp() - saved["base"]) / 60
    x = np.asarray(saved["features"])
    # Limit influence of one exceptional run; score errors without clipping.
    model["gram"] = (np.asarray(model["gram"]) + np.outer(x, x)).tolist()
    model["rhs"] = (np.asarray(model["rhs"]) + x * np.clip(error, -30, 30)).tolist()
    model["count"] += 1
    model["base_error"] += abs(error)
    candidate = abs(error - saved["correction"])
    model["model_error"] += candidate
    recent = model.setdefault("recent", [])
    recent.append([abs(error), candidate])
    del recent[:-50]


def scorecard(model: dict | None) -> dict:
    """Compare both estimates on the same first forecast for each observed stop."""
    if model is None:
        model = _empty()
    n = model["count"]
    recent = model.get("recent", [])
    count = len(recent)
    base = sum(row[0] for row in recent)
    candidate = sum(row[1] for row in recent)
    return {
        "count": n,
        "enabled": n >= 20
        and count >= 20
        and model["model_error"] < model["base_error"]
        and candidate < base,
        "baseline_mae": round(model["base_error"] / n, 2) if n else None,
        "candidate_mae": round(model["model_error"] / n, 2) if n else None,
        "recent_count": count,
        "recent_baseline_mae": round(base / count, 2) if count else None,
        "recent_candidate_mae": round(candidate / count, 2) if count else None,
    }


def annotate(store, trip, now):
    """Score first forecasts once per run/stop, then predict using prior observations."""
    model = store.get("model") or _empty()
    before = model["count"]
    run = f"run:{trip.trainNumber}:{trip.startDate}"
    history = store.get(run, {})
    source = trip.lastUpdatedAt
    live = trip.isLive and trip.trackingMode == "real-time"
    fresh = bool(live and source and -60 <= (now - source).total_seconds() <= 900)
    running = fresh and trip.status == "running"

    def stop_id(stop):
        return f"{stop.sequence}:{stop.stationCode}:{stop.scheduledArrival}"

    if history and live and source and trip.status in ("running", "completed"):
        for stop in trip.route:
            saved = history.get(stop_id(stop))
            observed = stop.actualArrival
            if (
                saved
                and not saved.get("scored")
                and stop.provenance == "observed"
                and stop.status in ("departed", "at-station")
                and observed
                and saved["issued"] < observed.timestamp()
                and observed <= min(now, source)
                and source.timestamp() > saved["source"]
            ):
                _learn(model, saved, observed)
                history[stop_id(stop)] = {"scored": True}

    report = scorecard(model)
    if model["count"] != before:
        store.put("model", model)
    if not running:
        if model["count"] != before:
            store.put(run, history, ttl=10 * 86400)
        return {"fresh": fresh, **report}

    weights = np.linalg.solve(model["gram"], model["rhs"])
    enabled = report["enabled"]
    last_eta = now
    delay = trip.delayMinutes
    if delay is None and trip.currentLocation:
        delay = trip.currentLocation.delayMinutes
    for stop in trip.route:
        if stop.status != "upcoming" or not stop.isHalt:
            continue
        scheduled = stop.scheduledArrival
        if not scheduled or stop.provenance == "observed":
            continue
        provider = stop.provenance == "predicted" and stop.actualArrival is not None
        if provider:
            base = stop.actualArrival
        elif delay is not None:
            base = scheduled + timedelta(minutes=delay)
        else:
            continue
        horizon = (base - now).total_seconds() / 60
        if horizon <= 0 or base <= last_eta:
            continue
        x = _features(horizon, delay or 0, provider)
        adjustment = round(max(-min(15, horizon / 2), min(15, float(weights @ x))), 2)
        if base + timedelta(minutes=adjustment) <= last_eta:
            adjustment = 0
        last_eta = base + timedelta(minutes=adjustment if enabled else 0)
        history.setdefault(
            stop_id(stop),
            {
                "base": base.timestamp(),
                "features": x,
                "issued": now.timestamp(),
                "source": source.timestamp(),
                "correction": adjustment,
            },
        )
        stop.forecast = {
            "eta": last_eta,
            "baseline": base,
            "method": "RailRadar" if provider else "Current delay",
            "adjusted": enabled,
        }
    if history:
        store.put(run, history, ttl=10 * 86400)
    return {"fresh": fresh, **report}
