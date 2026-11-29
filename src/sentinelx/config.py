"""Shared configuration and safety boundaries."""

from __future__ import annotations

from dataclasses import dataclass

WEATHER_LEVELS = {"Clear": 0.0, "Rain": 1.0, "Fog": 1.4, "Storm": 1.9}
CONGESTION_LEVELS = {"Low": 0.0, "Medium": 1.0, "High": 2.0, "Severe": 3.0}
TIME_LEVELS = {"Day": 0.0, "Evening": 0.7, "Night": 0.4, "Peak": 1.1}
TRAIN_LEVELS = {"Express": 0.0, "Passenger": 0.4, "Local": 0.7, "Freight": 1.0}


@dataclass(frozen=True, slots=True)
class ModelConfig:
    seed: int = 2026
    rows: int = 5200
    calibration_fraction: float = 0.25
    quantiles: tuple[float, float, float] = (0.10, 0.50, 0.90)
    max_iter: int = 110
    max_leaf_nodes: int = 17


DEFAULT_MODEL_CONFIG = ModelConfig()
