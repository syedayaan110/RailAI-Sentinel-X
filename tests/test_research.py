from datetime import datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sentinelx.live import IST
from sentinelx.live_store import transaction
from sentinelx.research import router

app = FastAPI()
app.include_router(router)
client = TestClient(app, base_url="http://testserver/api/v7/research")
owner = {"Authorization": "Bearer " + "c" * 64}
other = {"Authorization": "Bearer " + "b" * 64}
admin = {"Authorization": "Bearer " + "x" * 45}
today = datetime.now(IST).date().isoformat()
start = {"train": "12002", "start": today, "consent": True}
trip = f"trip:12002:{today}"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    for key in ("RAILAI_DATABASE_URL", "VERCEL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("RAILAI_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("RAILAI_RESEARCH_ENABLED", "1")
    monkeypatch.setenv("RAILAI_ADMIN_TOKEN", "x" * 45)
    with transaction() as db:
        db.put(
            trip,
            {
                "trip": {
                    "isLive": True,
                    "status": "running",
                    "trackingMode": "real-time",
                    "route": [
                        {"stationCode": code, "isHalt": True, "status": "at-station"}
                        for code in ("MTJ", "GWL", "BPL")
                    ],
                },
                "learning": {"fresh": True},
            },
            300,
        )


def platform(value="2A", **kwargs):
    return {
        "station": "GWL",
        "at": datetime.now(IST).isoformat(),
        "kind": "platform",
        "value": value,
        "source": "arrival",
        **kwargs,
    }


def report(*reports, headers=owner):
    return client.post("report", json={"reports": reports}, headers=headers)


def metrics():
    return client.get("admin", headers=admin).json()["passengers"]


def begin(headers=owner, **kwargs):
    result = client.post("start", json={**start, **kwargs}, headers=headers)
    assert result.status_code == 200, result.text


def test_authorization_privacy_and_config(monkeypatch):
    assert client.get("admin").status_code == 401
    assert client.get("admin", headers=owner).status_code == 401
    assert client.get("admin", headers=admin).headers["cache-control"] == "private, no-store"
    assert client.post("start", json=start).status_code == 401
    assert report(platform()).status_code == 403
    assert client.delete("withdraw").status_code == 401
    monkeypatch.setenv("VERCEL", "1")
    assert client.get("config").json()["sharing"] is False
    assert client.post("start", json=start, headers=owner).status_code == 503
    monkeypatch.delenv("RAILAI_ADMIN_TOKEN")
    assert client.get("admin", headers=admin).status_code == 503


def test_scope_is_checked():
    assert client.post("start", json=dict(start, consent=False), headers=owner).status_code == 422
    assert client.post("start", json=dict(start, train="12345"), headers=owner).status_code == 409
    with transaction() as store:
        t = store.get(trip)
        t["trip"]["trackingMode"] = "simulated"
        store.put(trip, t)
    assert client.post("start", json=start, headers=owner).status_code == 409


def test_payload_validation_and_batch_atomicity():
    begin()
    for fields in [
        {"station": "LAR"},
        {"lat": 26.8},
        {"value": "<b>"},
        {"value": "0"},
        {"at": "2020-01-01T00:00:00Z"},
        {"at": "2026-10-01T12:31:12"},
        {"at": (datetime.now(IST) + timedelta(hours=1)).isoformat()},
        {"value": 800, "kind": "delay", "source": "passenger"},
    ]:
        assert report(platform(), platform(**fields)).status_code == 422
    assert report(platform(70, kind="halt", source="extended")).status_code == 403
    assert metrics()["observations"] == 0


def test_agreement_conflict_and_deletion(monkeypatch):
    begin()
    begin(other)
    first = platform()
    assert report(first, first).json()["added"] == 1
    assert report(first).json()["duplicates"] == 1
    assert report(platform("3"), headers=other).status_code == 200
    data = metrics()
    assert data["duplicates"] == 2 and data["observations"] == 2
    assert data["conflicts"] == 1 and data["journeys"] == 1
    assert "GWL" not in client.get("admin", headers=admin).text
    assert report(platform("2A"), headers=other).status_code == 200
    assert metrics()["agreements"] == 1
    monkeypatch.setenv("RAILAI_RESEARCH_ENABLED", "0")
    assert client.delete("withdraw", headers=owner).status_code == 200
    assert client.delete("withdraw", headers=owner).status_code == 200
    assert metrics()["observations"] == 2
    monkeypatch.setenv("RAILAI_RESEARCH_ENABLED", "1")
    assert report(first).status_code == 403
    assert client.post("start", json=start, headers=owner).status_code == 409


def test_halt_fusion_and_expiry(monkeypatch):
    begin(automatic=True)
    begin(other, automatic=True)
    item = platform(60, kind="halt", source="scheduled")
    assert report(item).status_code == 422
    later = datetime.now(IST).timestamp() + 90
    monkeypatch.setattr("sentinelx.live_store.time.time", lambda: later)
    assert report(item).status_code == 200
    assert report(dict(item, value=66), headers=other).status_code == 200
    assert metrics()["median_agreed_halt_seconds"] == 63
    with transaction() as db:
        db.execute("UPDATE railai_live SET expiry=1 WHERE id LIKE 'consent:%'")
    assert metrics()["observations"] == 0
    assert report(item).status_code == 403
