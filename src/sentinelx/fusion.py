"""Weighted sensor fusion with age and disagreement gates."""

from __future__ import annotations

from statistics import median
from typing import Any


def fuse_readings(readings: list[dict[str, Any]], stale_after_min: float = 5.0) -> dict[str, Any]:
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for item in readings:
        source = str(item["source"])
        value = float(item["speed_kmh"])
        age = float(item["age_min"])
        confidence = float(item["confidence"])
        reason = None
        if not 0 <= value <= 220:
            reason = "speed outside permitted demo range"
        elif age < 0:
            reason = "negative reading age"
        elif age > stale_after_min:
            reason = "stale reading"
        elif not 0 < confidence <= 1:
            reason = "confidence must be in (0, 1]"
        if reason:
            rejected.append({"source": source, "reason": reason})
        else:
            accepted.append(
                {"source": source, "speed_kmh": value, "age_min": age, "confidence": confidence}
            )

    if not accepted:
        return {
            "fused_speed_kmh": None,
            "status": "no_valid_readings",
            "accepted": [],
            "rejected": rejected,
            "disagreement_kmh": None,
        }

    center = median(item["speed_kmh"] for item in accepted)
    inliers = []
    for item in accepted:
        if abs(item["speed_kmh"] - center) > 25:
            rejected.append({"source": item["source"], "reason": "sensor disagreement outlier"})
        else:
            inliers.append(item)
    if not inliers:
        return {
            "fused_speed_kmh": None,
            "status": "all_readings_rejected",
            "accepted": [],
            "rejected": rejected,
            "disagreement_kmh": None,
        }

    weights = [x["confidence"] / (1 + x["age_min"]) for x in inliers]
    total_weight = sum(weights)
    fused = sum(x["speed_kmh"] * w for x, w in zip(inliers, weights, strict=True)) / total_weight
    values = [x["speed_kmh"] for x in inliers]
    spread = max(values) - min(values) if len(values) > 1 else 0.0
    return {
        "fused_speed_kmh": round(fused, 2),
        "status": "review" if spread > 12 else "accepted",
        "accepted": [{"source": x["source"], "speed_kmh": x["speed_kmh"]} for x in inliers],
        "rejected": rejected,
        "disagreement_kmh": round(spread, 2),
        "method": "confidence divided by (1 + age_minutes), after stale/range/outlier checks",
    }
