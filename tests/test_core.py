import pytest

from sentinelx.corridor import random_scenario, simulate
from sentinelx.data import encode_journey, generate_journeys
from sentinelx.drift import DriftMonitor, run_drift_experiment
from sentinelx.fusion import fuse_readings
from sentinelx.ood import inspect_input
from sentinelx.service import predict_journey


def valid_row():
    return {
        "distance_km": 320,
        "weather": "Rain",
        "time_of_day": "Peak",
        "train_type": "Express",
        "congestion": "High",
        "visibility_km": 7,
        "upstream_delay_min": 20,
        "initial_delay_min": 12,
        "scheduled_eta": None,
    }


def test_generator_is_deterministic():
    xa, ya = generate_journeys(500, 44)
    xb, yb = generate_journeys(500, 44)
    assert (xa == xb).all()
    assert (ya == yb).all()


def test_generator_rejects_too_few_rows():
    with pytest.raises(ValueError):
        generate_journeys(100)


def test_feature_encoding_has_expected_width():
    assert encode_journey(valid_row()).shape == (8,)


def test_ood_flags_out_of_range_fields():
    row = valid_row()
    row["distance_km"] = 1200
    result = inspect_input(row)
    assert result["flagged"] and result["severity"] == "high"


def test_ood_accepts_in_range_fields():
    assert inspect_input(valid_row())["severity"] == "none"


def test_fusion_weights_recent_high_confidence_readings():
    result = fuse_readings(
        [
            {"source": "recent", "speed_kmh": 80, "age_min": 0, "confidence": 1.0},
            {"source": "old", "speed_kmh": 60, "age_min": 4, "confidence": 0.3},
        ]
    )
    assert result["fused_speed_kmh"] > 75


def test_fusion_rejects_everything_when_all_sources_stale():
    result = fuse_readings([{"source": "A", "speed_kmh": 80, "age_min": 30, "confidence": 0.8}])
    assert result["status"] == "no_valid_readings"


def test_fusion_bounds_outlier_removal():
    result = fuse_readings(
        [
            {"source": "A", "speed_kmh": 50, "age_min": 0, "confidence": 0.8},
            {"source": "B", "speed_kmh": 52, "age_min": 0, "confidence": 0.8},
            {"source": "C", "speed_kmh": 110, "age_min": 0, "confidence": 0.8},
        ]
    )
    assert result["fused_speed_kmh"] < 60
    assert len(result["rejected"]) == 1


def test_corridor_scenario_is_repeatable():
    assert random_scenario(7) == random_scenario(7)


def test_corridor_lookahead_sorts_and_calculates_invariants():
    result = simulate(random_scenario(9, 5))
    lookahead = next(x for x in result["results"] if x["policy"] == "Look-ahead")
    assert len(lookahead["timeline"]) == 5
    assert all(x["finish_min"] >= x["start_min"] for x in lookahead["timeline"])


def test_corridor_caps_combinatorial_scenario_size():
    with pytest.raises(ValueError):
        simulate(random_scenario(4, 9))


def test_page_hinkley_monitor_flags_persistent_positive_shift():
    monitor = DriftMonitor(threshold=3)
    seen = False
    for value in [0.0] * 20 + [4.0] * 20:
        seen = monitor.update(value) or seen
    assert seen


def test_experiment_returns_detection_after_injection():
    result = run_drift_experiment(3, 400, 200)
    assert result["detected_at"] is not None
    assert result["detected_at"] >= 200


def test_prediction_model_returns_ordered_quantiles():
    result = predict_journey(valid_row())
    p = result["prediction"]
    assert p["delay_p10_min"] <= p["delay_p50_min"] <= p["delay_p90_min"]
    assert result["risk"]["score"] >= 0


@pytest.mark.parametrize("command", ["doctor", "benchmark", "simulate", "drift"])
def test_cli_reports_parseable_reproducible_results(command, capsys, monkeypatch):
    import json

    from sentinelx.cli import main

    args = ["sentinelx", command]
    if command in ("simulate", "drift"):
        args.extend(["--seed", "17"])
    monkeypatch.setattr("sys.argv", args)
    main()
    report = json.loads(capsys.readouterr().out)
    if command == "doctor":
        assert report["status"] == "ok" and report["training_rows"] > 0
    elif command == "benchmark":
        assert report["rows"]["fit"] > 0 and report["metrics"]
    elif command == "simulate":
        assert report == json.loads(json.dumps(simulate(random_scenario(17))))
    else:
        assert report["detected_at"] is not None


def test_sensor_rejections_and_eta_timezone():
    from datetime import datetime

    from sentinelx.fusion import fuse_readings
    from sentinelx.service import _eta_window

    readings = [
        dict(source="test", speed_kmh=v, age_min=a, confidence=c)
        for v, a, c in [(12, -1, 1), (30, 0, 0), (0, 1, 1), (100, 1, 1)]
    ]
    result = fuse_readings(readings)
    assert result["status"] == "all_readings_rejected" and len(result["rejected"]) == 4
    assert _eta_window(datetime(2026, 7, 1), 1, 2, 3)["median"] == "2026-07-01T00:02:00+00:00"
