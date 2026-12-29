"""Explainable heuristic advisory flags. The score is not an accident probability."""

from __future__ import annotations

from typing import Any


def assess_risk(row: dict[str, Any], ood: dict[str, Any]) -> dict[str, Any]:
    factors: list[dict[str, Any]] = []
    score = 0.0

    def add(label: str, points: float, reason: str) -> None:
        nonlocal score
        score += points
        if points:
            factors.append({"factor": label, "points": round(points, 1), "reason": reason})

    add(
        "Congestion",
        9 * float({"Low": 0, "Medium": 1, "High": 2, "Severe": 3}[row["congestion"]]),
        "Synthetic corridor congestion level",
    )
    add(
        "Weather",
        7 * float({"Clear": 0, "Rain": 1, "Fog": 1.4, "Storm": 1.9}[row["weather"]]),
        "Synthetic weather severity category",
    )
    add(
        "Visibility",
        min(18, max(0, (15 - float(row["visibility_km"])) * 1.2)),
        "Low visibility increases uncertainty in this demo heuristic",
    )
    add(
        "Upstream delay",
        min(15, max(0, float(row["upstream_delay_min"]) * 0.18)),
        "Upstream delay can propagate through a route",
    )
    add(
        "OOD input",
        18 if ood["severity"] == "high" else (8 if ood["flagged"] else 0),
        "Input is outside or unusual for this synthetic model",
    )
    score = min(100.0, score)
    band = "Elevated" if score >= 55 else ("Watch" if score >= 25 else "Routine")
    return {
        "score": round(score, 1),
        "band": band,
        "meaning": (
            "Heuristic review-priority indicator; not an accident "
            "probability or safety certification."
        ),
        "factors": factors,
    }
