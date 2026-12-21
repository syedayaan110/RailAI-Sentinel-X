import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from sentinelx import passenger as p
from sentinelx.live import Trip

client = TestClient(app)


def test_export_preserves_native_tree_predictions():
    for features, target in p.trained()["checks"]:
        assert p.gain(features) == pytest.approx(target, abs=0.00001)
    card = client.get("/api/v7/model").json()
    assert card["trains"] == 92
    assert card["test"]["mae"] < 9.3151


def test_scheduled_leg():
    leg = dict(
        departure_delay=13,
        scheduled_minutes=40,
        distance_km=55,
        departure_hour_ist=10,
        origin_date="2026-03-01",
    )
    response = client.post("/api/v7/arrival", json=leg).json()
    assert response["low"] < response["delay_min"] < response["high"]
    for key, val in [("distance_km", 250), ("departure_hour_ist", 24), ("extra", 1)]:
        assert client.post("/api/v7/arrival", json={**leg, key: val}).status_code == 422


def test_eligible_next_halt_only():
    a = dict(
        sequence=1,
        stationName="First",
        stationCode="A",
        status="departed",
        isHalt=True,
        provenance="observed",
        scheduledDeparture="2026-03-01T04:30Z",
        actualDeparture="2026-03-01T04:43Z",
        distance=120,
    )
    b = dict(
        sequence=2,
        stationName="Next",
        stationCode="B",
        status="upcoming",
        isHalt=True,
        scheduledArrival="2026-03-01T05:10Z",
        distance=175,
    )
    t = Trip(
        trainNumber="12002",
        trainName="Fixture",
        startDate="2026-03-01",
        lastUpdatedAt="2026-03-01T04:45Z",
        status="running",
        isLive=True,
        trackingMode="real-time",
        route=[a, b],
    )
    assert p.next_prediction(t, True)["next"] == "B"
    assert p.next_prediction(t, False) is None
    t.route[0].provenance = "predicted"
    assert p.next_prediction(t, True) is None


def test_history_and_exclusions():
    route = client.get("/api/v7/history?train=12002&station=lar").json()
    stop = route["stops"]["LAR"]
    assert len(stop["records"]) == 6
    assert stop["windows"]["all"][0] >= stop["windows"]["30"][0] > 0
    rows = client.get("/api/v7/station", params={"station": "LAR", "previous": stop["prev"]}).json()
    assert not rows["incidents"] and any(t["train"] == "12002" for t in rows["trains"])
    assert client.get("/api/v7/history?train=00000").status_code == 404
    assert (
        client.get(
            "/api/v7/records?train=12002&station=LAR&start=2026-03-01&end=2025-01-01"
        ).status_code
        == 422
    )
    assert client.get("/api/v7/search?q=12002").json()["matches"][0]["number"] == "12002"


def test_conditional_halts_and_historical_platforms():
    url = "?train=12002&station=LAR"
    assert client.get("/api/v7/halt" + url + "&elapsed=250").json()["remaining"] is None
    assert client.get("/api/v7/halt" + url + "&elapsed=-1").status_code == 422
    pf = client.get("/api/v7/platform" + url).json()
    assert pf["observations"] >= 20 and 0 < pf["ranked"][0]["share"] <= 1


def test_downloads():
    assert client.get("/sw.js").status_code == 200
    for icon in client.get("/manifest.webmanifest").json()["icons"]:
        assert client.get(icon["src"]).is_success
    assert client.get("/RailAI-7-Android.apk").content.startswith(b"PK")
    assert json.loads(Path("src/sentinelx/bundle/model.json").read_text())["version"] == "7.0.0"
