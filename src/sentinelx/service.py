"""Application services shared by the CLI and web API."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sentinelx.data import encode_journey
from sentinelx.delay_model import train_default
from sentinelx.ood import inspect_input
from sentinelx.realdata import model_status, predict_real_delay
from sentinelx.risk import assess_risk

ROOT = Path(__file__).resolve().parents[2]
REAL_MODEL_PATH = ROOT / "models" / "railai_delay_v6_2.joblib"


def predict_journey(row: dict[str, Any]) -> dict[str, Any]:
    ood = inspect_input(row)
    risk = assess_risk(row, ood)
    if REAL_MODEL_PATH.is_file():
        result = predict_real_delay(row, REAL_MODEL_PATH)
        return {
            **result,
            "eta_window": _eta_window(
                row.get("scheduled_eta"),
                result["prediction"]["delay_p10_min"],
                result["prediction"]["delay_p50_min"],
                result["prediction"]["delay_p90_min"],
            ),
            "ood": ood,
            "risk": risk,
            "notice": result["notice"],
        }

    model = train_default()
    p10, p50, p90 = model.predict(encode_journey(row))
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
            "name": (
                "Synthetic quantile gradient-boosting baseline "
                "+ split-conformal interval correction"
            ),
            "training_rows": model.training_rows,
            "calibration_rows": model.calibration_rows,
            "synthetic_only": True,
        },
        "notice": (
            "Synthetic research/demo fallback. The user's dataset model has not been installed yet."
        ),
    }


def _eta_window(
    scheduled_eta: datetime | None, p10: float, p50: float, p90: float
) -> dict[str, str] | None:
    if scheduled_eta is None:
        return None
    if scheduled_eta.tzinfo is None:
        scheduled_eta = scheduled_eta.replace(tzinfo=UTC)
    from datetime import timedelta

    def iso(delay: float) -> str:
        return (scheduled_eta + timedelta(minutes=delay)).isoformat()

    return {"early_bound": iso(p10), "median": iso(p50), "late_bound": iso(p90)}


def benchmark_summary() -> dict[str, Any]:
    status = model_status(REAL_MODEL_PATH)
    if status["status"] == "ready":
        return {
            "scope": "user-supplied labelled railway dataset; see dataset manifest",
            "metrics": status["metrics"],
            "rows": {"fit": status["training_rows"], "calibration": status["calibration_rows"]},
            "synthetic_only": False,
        }
    model = train_default()
    return {
        "scope": "synthetic digital-twin data only",
        "metrics": model.metrics,
        "rows": {"fit": model.training_rows, "calibration": model.calibration_rows},
        "synthetic_only": True,
        "caveats": [
            "No real Indian Railways records are used.",
            "Synthetic validation scores are not evidence of field prediction accuracy.",
            "The user-provided dataset model is not yet installed.",
        ],
    }
