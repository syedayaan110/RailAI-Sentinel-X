"""Guard the browser defaults and independently check synthetic validation results."""
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pytest
from sklearn.model_selection import train_test_split

from sentinelx.config import ModelConfig
from sentinelx.data import generate_journeys
from sentinelx.delay_model import train_default


class NumericDefaults(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        field = dict(attrs)
        if tag == "input" and field.get("type") == "number" and "value" in field:
            self.fields[field["id"]] = field


def test_default_journey_passes_number_constraints():
    parser = NumericDefaults()
    parser.feed((Path(__file__).parents[1] / "public/index.html").read_text(encoding="utf-8"))
    for key in ("distance", "visibility", "initial", "upstream"):
        field = parser.fields[key]
        value, low, high = (Decimal(field[k]) for k in ("value", "min", "max"))
        assert low <= value <= high
        step = field.get("step", "1")
        if step != "any":
            assert (value - low) % Decimal(step) == 0, key


def test_published_metrics_use_unseen_rows():
    cfg = ModelConfig(seed=94, rows=400, max_iter=8)
    model = train_default(cfg)
    x, y = generate_journeys(cfg.rows, cfg.seed)
    pool, _ = train_test_split(
        np.arange(cfg.rows), test_size=cfg.calibration_fraction, random_state=cfg.seed
    )
    fit, valid = train_test_split(pool, test_size=0.2, random_state=cfg.seed + 1)
    lower, mid, upper = np.array([model.predict(row) for row in x[valid]]).T
    actual = y[valid]
    metrics = model.metrics
    assert metrics["validation_corrected_coverage"] == pytest.approx(
        np.mean((actual >= lower) & (actual <= upper))
    )
    assert metrics["validation_corrected_width_min"] == pytest.approx(np.mean(upper - lower))
    designs = np.column_stack((np.ones(cfg.rows), x))
    coeff = np.linalg.lstsq(designs[fit], y[fit], rcond=None)[0]
    for prefix, prediction in [
        ("validation_median_baseline", np.median(y[fit])),
        ("validation_linear", designs[valid] @ coeff),
        ("validation", mid),
    ]:
        error = actual - prediction
        assert metrics[prefix + "_mae_min"] == pytest.approx(np.mean(np.abs(error)))
        assert metrics[prefix + "_rmse_min"] == pytest.approx(np.sqrt(np.mean(error**2)))
