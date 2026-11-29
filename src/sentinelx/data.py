"""Deterministic synthetic journey generator and schema guards."""

from __future__ import annotations

from typing import Any

import numpy as np

from sentinelx.config import (
    CONGESTION_LEVELS,
    TIME_LEVELS,
    TRAIN_LEVELS,
    WEATHER_LEVELS,
)

FEATURE_NAMES = (
    "distance_km",
    "weather_severity",
    "time_pressure",
    "train_type_factor",
    "congestion_level",
    "visibility_km",
    "upstream_delay_min",
    "initial_delay_min",
)


def encode_journey(row: dict[str, Any]) -> np.ndarray:
    """Convert a validated journey dictionary into the model's fixed numeric features."""
    return np.asarray(
        [
            float(row["distance_km"]),
            WEATHER_LEVELS[row["weather"]],
            TIME_LEVELS[row["time_of_day"]],
            TRAIN_LEVELS[row["train_type"]],
            CONGESTION_LEVELS[row["congestion"]],
            float(row["visibility_km"]),
            float(row["upstream_delay_min"]),
            float(row["initial_delay_min"]),
        ],
        dtype=np.float64,
    )


def generate_journeys(rows: int = 5200, seed: int = 2026) -> tuple[np.ndarray, np.ndarray]:
    """Generate a reproducible, intentionally simplified railway-like synthetic dataset."""
    if rows < 200:
        raise ValueError("rows must be at least 200")
    rng = np.random.default_rng(seed)
    distance = rng.uniform(20, 850, rows)
    weather = rng.choice([0.0, 1.0, 1.4, 1.9], rows, p=[0.58, 0.22, 0.14, 0.06])
    time_pressure = rng.choice([0.0, 0.7, 0.4, 1.1], rows, p=[0.42, 0.20, 0.23, 0.15])
    train_factor = rng.choice([0.0, 0.4, 0.7, 1.0], rows, p=[0.31, 0.38, 0.18, 0.13])
    congestion = rng.choice([0.0, 1.0, 2.0, 3.0], rows, p=[0.28, 0.40, 0.25, 0.07])
    visibility = np.clip(rng.lognormal(mean=4.4, sigma=0.62, size=rows), 0.3, 80)
    upstream = np.clip(rng.gamma(shape=1.8, scale=8.0, size=rows) - 5, 0, 100)
    initial = np.clip(rng.normal(loc=8, scale=13, size=rows), -12, 100)
    noise = rng.normal(0, 5.2, rows)

    # This is a toy synthetic process, not a fit to Indian Railways operating data.
    visibility_pressure = np.clip((18 - visibility) / 12, 0, 2.0)
    target = (
        1.8
        + 0.026 * distance
        + 4.5 * weather
        + 2.7 * congestion
        + 1.8 * time_pressure
        + 2.0 * train_factor
        + 0.24 * upstream
        + 0.38 * initial
        + 4.1 * visibility_pressure
        + 1.15 * congestion * weather
        + 0.004 * distance * congestion
        + noise
    )
    X = np.column_stack(
        [distance, weather, time_pressure, train_factor, congestion, visibility, upstream, initial]
    )
    y = np.clip(target, -25, 240)
    return X.astype(np.float64), y.astype(np.float64)


def feature_ranges() -> dict[str, tuple[float, float]]:
    return {
        "distance_km": (20, 850),
        "visibility_km": (0.3, 80),
        "upstream_delay_min": (0, 100),
        "initial_delay_min": (-12, 100),
    }
