from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_health_is_explicitly_demo_only():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["environment"] in {"synthetic-demo", "user-dataset-model"}
    assert "never use" in response.json()["safety"].lower()


def test_homepage_serves_browser_app():
    response = client.get("/")
    assert response.status_code == 200
    assert "RailAI Sentinel X" in response.text


def test_prediction_returns_ordered_quantiles_and_heuristic_risk():
    response = client.post(
        "/api/predict", json={"distance_km": 280, "weather": "Fog", "visibility_km": 4}
    )
    assert response.status_code == 200
    data = response.json()
    p = data["prediction"]
    assert p["delay_p10_min"] <= p["delay_p50_min"] <= p["delay_p90_min"]
    assert "not an accident probability" in data["risk"]["meaning"].lower()
    assert data["model"]["synthetic_only"] is True


def test_prediction_rejects_bad_categories():
    response = client.post("/api/predict", json={"distance_km": 20, "weather": "Monsoon"})
    assert response.status_code == 422


def test_fusion_rejects_stale_and_outlier_readings():
    response = client.post(
        "/api/fusion",
        json={
            "readings": [
                {"source": "A", "speed_kmh": 70, "age_min": 0, "confidence": 0.9},
                {"source": "B", "speed_kmh": 73, "age_min": 1, "confidence": 0.8},
                {"source": "C", "speed_kmh": 160, "age_min": 0, "confidence": 0.9},
                {"source": "D", "speed_kmh": 68, "age_min": 9, "confidence": 0.9},
            ]
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["fused_speed_kmh"] is not None
    reasons = " ".join(x["reason"] for x in data["rejected"])
    assert "stale" in reasons
    assert "outlier" in reasons


def test_fusion_handles_zero_valid_readings():
    response = client.post(
        "/api/fusion",
        json={
            "readings": [
                {"source": "A", "speed_kmh": 300, "age_min": 0, "confidence": 0.9},
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["status"] == "no_valid_readings"


def test_corridor_compares_all_four_policies():
    response = client.get("/api/corridor/sample?seed=8")
    assert response.status_code == 200
    assert [x["policy"] for x in response.json()["results"]] == [
        "FCFS",
        "Priority",
        "Smith",
        "Look-ahead",
    ]


def test_corridor_validates_duplicate_ids():
    payload = {
        "trains": [
            {
                "train_id": "A",
                "train_type": "Express",
                "arrival_min": 0,
                "run_min": 20,
                "weight": 3,
            },
            {
                "train_id": "A",
                "train_type": "Freight",
                "arrival_min": 5,
                "run_min": 25,
                "weight": 1,
            },
        ]
    }
    response = client.post("/api/corridor", json=payload)
    assert response.status_code == 422


def test_drift_experiment_detects_injected_change():
    response = client.post("/api/drift", json={"seed": 12, "length": 500, "shift_at": 250})
    assert response.status_code == 200
    data = response.json()
    assert data["detected_at"] is not None
    assert data["detected_at"] >= data["injected_shift_at"]


def test_drift_rejects_shift_outside_stream():
    response = client.post("/api/drift", json={"length": 100, "shift_at": 110})
    assert response.status_code == 422


def test_benchmarks_expose_synthetic_scope():
    response = client.get("/api/benchmarks")
    assert response.status_code == 200
    assert "synthetic" in response.json()["scope"]
    assert response.json()["metrics"]["validation_mae_min"] >= 0


def test_prediction_returns_eta_window_when_schedule_is_supplied():
    response = client.post(
        "/api/predict",
        json={
            "distance_km": 280,
            "scheduled_eta": "2026-11-29T10:00:00+00:00",
        },
    )
    assert response.status_code == 200
    assert response.json()["eta_window"]["median"].startswith("2026-11-29T")


def test_prediction_flags_values_outside_synthetic_training_ranges():
    response = client.post(
        "/api/predict",
        json={
            "distance_km": 920,
            "visibility_km": 95,
            "upstream_delay_min": 170,
            "initial_delay_min": 160,
        },
    )
    assert response.status_code == 200
    assert response.json()["ood"]["flagged"] is True
    assert response.json()["ood"]["severity"] == "high"
