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
    model["model_error"] += abs(error - saved["correction"])


def annotate(store, trip, now):
    """Score first forecasts once per run/stop, then predict using prior observations."""
    model = store.get("model", _empty())
    run = f"run:{trip.trainNumber}:{trip.startDate}"
    history = store.get(run, {})
    source = trip.lastUpdatedAt
    live = trip.isLive and trip.trackingMode == "real-time"
    fresh = bool(live and source and -60 <= (now - source).total_seconds() <= 900)
    running = fresh and trip.status == "running"

    def stop_id(stop):
        return f"{stop.sequence}:{stop.stationCode}:{stop.scheduledArrival}"

    if live and source and trip.status in ("running", "completed"):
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

    n = model["count"]
    weights = np.linalg.solve(model["gram"], model["rhs"])
    enabled = n >= 20 and model["model_error"] < model["base_error"]
    delay = trip.delayMinutes
    if delay is None and trip.currentLocation:
        delay = trip.currentLocation.delayMinutes
    for stop in trip.route:
        if not running or stop.status != "upcoming" or not stop.isHalt:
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
        if horizon <= 0:
            continue
        x = _features(horizon, delay or 0, provider)
        adjustment = round(max(-min(15, horizon / 2), min(15, float(weights @ x))), 2)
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
            "eta": base + timedelta(minutes=adjustment if enabled else 0),
            "baseline": base,
            "method": "RailRadar" if provider else "Current delay",
            "adjusted": enabled,
        }
    if history:
        store.put(run, history, ttl=10 * 86400)
    if n:
        store.put("model", model)
    return {
        "fresh": fresh,
        "count": n,
        "enabled": enabled,
        "baseline_mae": round(model["base_error"] / n, 2) if n else None,
        "candidate_mae": round(model["model_error"] / n, 2) if n else None,
    }
