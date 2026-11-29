"""Quantile gradient boosting with a held-out split-conformal interval correction."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

from sentinelx.config import DEFAULT_MODEL_CONFIG, ModelConfig
from sentinelx.data import generate_journeys


@dataclass(slots=True)
class DelayModel:
    models: dict[float, HistGradientBoostingRegressor]
    lower_adjustment: float
    upper_adjustment: float
    metrics: dict[str, float]
    training_rows: int
    calibration_rows: int

    def predict(self, features: np.ndarray) -> tuple[float, float, float]:
        row = np.asarray(features, dtype=np.float64).reshape(1, -1)
        raw = {q: float(model.predict(row)[0]) for q, model in self.models.items()}
        p10 = raw[0.10] - self.lower_adjustment
        p50 = raw[0.50]
        p90 = raw[0.90] + self.upper_adjustment
        p10 = min(p10, p50)
        p90 = max(p90, p50)
        return tuple(float(np.clip(v, -30, 300)) for v in (p10, p50, p90))


@lru_cache(maxsize=2)
def train_default(config: ModelConfig = DEFAULT_MODEL_CONFIG) -> DelayModel:
    X, y = generate_journeys(config.rows, config.seed)
    X_fit, X_cal, y_fit, y_cal = train_test_split(
        X,
        y,
        test_size=config.calibration_fraction,
        random_state=config.seed,
    )
    X_train, X_valid, y_train, y_valid = train_test_split(
        X_fit, y_fit, test_size=0.2, random_state=config.seed + 1
    )
    models: dict[float, HistGradientBoostingRegressor] = {}
    for q in config.quantiles:
        model = HistGradientBoostingRegressor(
            loss="quantile",
            quantile=q,
            max_iter=config.max_iter,
            max_leaf_nodes=config.max_leaf_nodes,
            l2_regularization=2.0,
            learning_rate=0.08,
            random_state=config.seed,
        )
        model.fit(X_train, y_train)
        models[q] = model

    valid_mid = models[0.50].predict(X_valid)
    valid_lower = models[0.10].predict(X_valid)
    valid_upper = models[0.90].predict(X_valid)
    mae = float(mean_absolute_error(y_valid, valid_mid))

    cal_lower = models[0.10].predict(X_cal)
    cal_upper = models[0.90].predict(X_cal)
    # One-sided nonconformity scores. A single symmetric correction is robust and simple to audit.
    scores = np.maximum.reduce([cal_lower - y_cal, y_cal - cal_upper, np.zeros_like(y_cal)])
    alpha = 0.20
    rank = min(len(scores) - 1, int(np.ceil((len(scores) + 1) * (1 - alpha))) - 1)
    correction = float(np.partition(scores, rank)[rank])
    coverage = float(np.mean((y_cal >= cal_lower - correction) & (y_cal <= cal_upper + correction)))
    width = float(np.mean((cal_upper + correction) - (cal_lower - correction)))
    valid_interval_coverage = float(np.mean((y_valid >= valid_lower) & (y_valid <= valid_upper)))
    metrics = {
        "validation_mae_min": mae,
        "validation_raw_p10_p90_coverage": valid_interval_coverage,
        "calibration_interval_coverage": coverage,
        "calibration_interval_width_min": width,
    }
    return DelayModel(
        models=models,
        lower_adjustment=correction,
        upper_adjustment=correction,
        metrics=metrics,
        training_rows=len(y_train),
        calibration_rows=len(y_cal),
    )
