"""Application services shared by the CLI and web API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sentinelx.data import encode_journey
from sentinelx.delay_model import train_default
from sentinelx.ood import inspect_input
from sentinelx.risk import assess_risk


def predict_journey(row: dict[str, Any]) -> dict[str, Any]:
    ood = inspect_input(row)
    model = train_default()
    p10, p50, p90 = model.predict(encode_journey(row))
    risk = assess_risk(row, ood)
    return {
        "prediction": {
            "delay_p10_min": round(p10, 1),
            "delay_p50_min": round(p50, 1),
            "delay_p90_min": round(p90, 1),
            "interval_width_min": round(p90 - p10, 1),
        },
        "eta_window": _eta_window(row.get("scheduled_eta"), p10, p50, p90),
        "ood": ood,
        "risk": risk,
        "model": {
            "name": "Synthetic quantile gradient-boosting baseline + split-conformal interval correction",
            "training_rows": model.training_rows,
            "calibration_rows": model.calibration_rows,
            "synthetic_only": True,
        },
        "notice": "Synthetic research/demo result. Not live train tracking or operational guidance.",
    }


def _eta_window(scheduled_eta: datetime | None, p10: float, p50: float, p90: float) -> dict[str, str] | None:
    if scheduled_eta is None:
        return None
    if scheduled_eta.tzinfo is None:
        scheduled_eta = scheduled_eta.replace(tzinfo=timezone.utc)
    from datetime import timedelta

    def iso(delay: float) -> str:
        return (scheduled_eta + timedelta(minutes=delay)).isoformat()

    return {"early_bound": iso(p10), "median": iso(p50), "late_bound": iso(p90)}


def benchmark_summary() -> dict[str, Any]:
    model = train_default()
    return {
        "scope": "synthetic digital-twin data only",
        "metrics": model.metrics,
        "rows": {"fit": model.training_rows, "calibration": model.calibration_rows},
        "caveats": [
            "No real Indian Railways records are used.",
            "Synthetic validation scores are not evidence of field prediction accuracy.",
            "The interval correction is calibrated on a synthetic holdout only.",
        ],
    }
