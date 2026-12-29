"""Transparent range and category guards for unfamiliar input."""

from __future__ import annotations

from typing import Any

from sentinelx.config import CONGESTION_LEVELS, TIME_LEVELS, TRAIN_LEVELS, WEATHER_LEVELS
from sentinelx.data import feature_ranges


def inspect_input(row: dict[str, Any]) -> dict[str, Any]:
    warnings: list[str] = []
    for key, options in (
        ("weather", WEATHER_LEVELS),
        ("congestion", CONGESTION_LEVELS),
        ("time_of_day", TIME_LEVELS),
        ("train_type", TRAIN_LEVELS),
    ):
        if row.get(key) not in options:
            warnings.append(f"Unsupported {key}: {row.get(key)!r}")
    for key, (low, high) in feature_ranges().items():
        value = float(row[key])
        if not low <= value <= high:
            warnings.append(f"{key} is outside the synthetic training range [{low}, {high}]")
    severe = any("outside the synthetic training range" in item for item in warnings)
    return {
        "flagged": bool(warnings),
        "severity": "high" if severe else ("review" if warnings else "none"),
        "warnings": warnings,
    }
