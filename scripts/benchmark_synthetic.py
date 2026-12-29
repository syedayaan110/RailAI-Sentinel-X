"""Compare point estimates and prediction intervals on synthetic journeys."""

import json
import platform
from dataclasses import asdict

import numpy as np
import sklearn
from threadpoolctl import threadpool_limits

from sentinelx.config import ModelConfig
from sentinelx.delay_model import train_default


def evaluate(seed):
    config = ModelConfig(seed=seed)
    model = train_default(config)
    return {
        "config": asdict(config),
        "rows": {
            "train": model.training_rows,
            "calibration": model.calibration_rows,
            "validation": config.rows - model.training_rows - model.calibration_rows,
        },
        "metrics": {k: round(v, 6) for k, v in model.metrics.items()},
    }


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(
            json.dumps(
                {
                    "scope": "synthetic journeys only",
                    "python": platform.python_version(),
                    "numpy": np.__version__,
                    "scikit-learn": sklearn.__version__,
                    "runs": [evaluate(seed) for seed in range(2026, 2031)],
                },
                indent=2,
                allow_nan=False,
            )
        )
