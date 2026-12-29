import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import app
from sentinelx import live
from sentinelx.arrival import annotate
from sentinelx.live_store import transaction

client = TestClient(app)
track = "/api/live/track"
query = {"number": "12002"}
sample = Path(__file__).parents[1] / "public" / "tracker" / "sample.json"


@pytest.fixture(autouse=True)
def private_store(monkeypatch, tmp_path):
    monkeypatch.delenv("RAILAI_DATABASE_URL", raising=False)
    monkeypatch.setenv("RAILAI_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("RAILRADAR_API_KEY", "server-only-test")

    def unexpected(*args, **kwargs):
        raise AssertionError("Unexpected network call")

    monkeypatch.setattr(httpx, "get", unexpected)


def test_no_key_and_bad_inputs(monkeypatch):
    monkeypatch.delenv("RAILRADAR_API_KEY")
    assert client.get("/api/live/config").json()["configured"] is False
    assert client.post(track, json=query).status_code == 503
    for bad in ({"number": "../12"}, {"number": "12002", "start": "bad"}, dict(query, token="key")):
        assert client.post(track, json=bad).status_code == 422
    assert client.get("/lab", follow_redirects=False).headers["location"] == "/lab.html"
    assert "Research tools" in client.get("/lab").text


def test_contract_cache_and_safe_projection(monkeypatch):
    data = json.loads(sample.read_text())["trip"]
    data["startDate"] = datetime.now(live.IST).date().isoformat()
    data["route"].reverse()
    data["geometry"] = {"format": "coordinates", "coordinates": [[25.1, 78], [28.22, 77.1]]}
    data["other"] = "server-only-test"
    count = 0

    def get(url, params, headers, timeout):
        nonlocal count
        count += 1
        assert params["includeCoordinates"] == "true" and params["geometry"] == "true"
        assert url == "https://api.railradar.in/v1/trains/12002/live"
        assert headers["Authorization"] == "Bearer server-only-test"
        return httpx.Response(
            200, json={"success": True, "data": data}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", get)
    result = client.post(track, json=query)
    assert result.status_code == 200 and "server-only-test" not in result.text
    assert result.json()["trip"]["route"][0]["stationCode"] == "NDLS"
    assert result.json()["trip"]["geometry"]["coordinates"][0] == [25.1, 78]
    assert not result.json()["learning"]["fresh"]
    assert client.post(track, json=dict(query, start=data["startDate"])).json()["cached"]
    assert count == 1


@pytest.mark.parametrize(
    ("upstream", "expected"),
    [(404, 404), (401, 503), (429, 429), (422, 422), (500, 502), (200, 502)],
)
def test_errors_do_not_leak(monkeypatch, upstream, expected):
    def get(url, **kwargs):
        return httpx.Response(upstream, text="server-only-test", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    r = client.post(track, json=query)
    assert r.status_code == expected and "server-only-test" not in r.text


def test_limits_and_concurrent_requests():
    def request(_):
        try:
            return live.reserve("trip:12002:None")
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(request, range(6)))
    assert results.count(None) == 1 and results.count(409) == 5
    for size, age in [(20, 5), (480, 3600)]:
        with transaction() as store:
            store.put("requests", [store.now - age] * size)
        assert client.post(track, json={"number": "12952"}).status_code == 429


def trip(now):
    return live.Trip.model_validate(
        {
            "trainNumber": "12002",
            "trainName": "Fixture",
            "startDate": now.date(),
            "lastUpdatedAt": now,
            "status": "running",
            "isLive": True,
            "trackingMode": "real-time",
            "delayMinutes": 5,
            "route": [
                {
                    "isHalt": True,
                    "status": "upcoming",
                    "sequence": 4.25,
                    "stationCode": "ABC",
                    "stationName": "Test",
                    "scheduledArrival": now + timedelta(minutes=30),
                    "actualArrival": now + timedelta(minutes=35),
                    "provenance": "predicted",
                }
            ],
        }
    )


def update(t, now):
    with transaction() as store:
        return annotate(store, t, now)


def test_labels_require_new_observations_from_same_run():
    now = datetime.now(live.IST)
    t = trip(now)
    assert update(t, now)["count"] == 0
    stop = t.route[0]
    assert stop.forecast["eta"] == stop.actualArrival
    later = now + timedelta(hours=1)
    stop.status = "departed"
    t.lastUpdatedAt = later
    assert update(t, later)["count"] == 0
    stop.provenance = "observed"
    t.trackingMode = "simulated"
    assert update(t, later)["count"] == 0
    t.trackingMode = "real-time"
    t.startDate += timedelta(days=1)
    assert update(t, later)["count"] == 0
    t.startDate = now.date()
    t.status = "completed"
    assert update(t, later)["count"] == 1
    assert update(t, later)["count"] == 1


def test_no_training_from_stale_or_simulated_reports():
    now = datetime.now(live.IST)
    t = trip(now)
    t.lastUpdatedAt -= timedelta(minutes=16)
    assert not update(t, now)["fresh"]
    t.trackingMode = "simulated"
    t.lastUpdatedAt = now
    assert not update(t, now)["fresh"]
    assert t.route[0].forecast is None
    with transaction() as state:
        assert not state.get(f"run:12002:{now.date()}")


def test_candidate_must_improve_on_future_labels():
    origin = datetime.now(live.IST) - timedelta(days=20)
    for i in range(20):
        now = origin + timedelta(days=i)
        t = trip(now)
        assert not update(t, now)["enabled"]
        stop = t.route[0]
        stop.actualArrival += timedelta(minutes=8)
        stop.status = "at-station"
        stop.provenance = "observed"
        t.lastUpdatedAt = now + timedelta(minutes=45)
        scores = update(t, t.lastUpdatedAt)
    assert scores["enabled"] and scores["candidate_mae"] < scores["baseline_mae"]
    now = origin + timedelta(days=20)
    t = trip(now)
    t.route[0].actualArrival = None
    update(t, now)
    f = t.route[0].forecast
    assert f["method"] == "Current delay" and f["baseline"] < f["eta"] <= f["baseline"] + timedelta(
        minutes=15
    )


def test_expiry_index_keeps_unlimited_records_and_discards_zero_ttl():
    with transaction() as store:
        store.put("permanent", {"value": 1})
        store.put("zero", {"value": 2}, ttl=0)
        store.put("future", {"value": 3}, ttl=3600)
    with transaction() as store:
        assert store.get("permanent") == {"value": 1}
        assert store.get("zero") is None
        assert store.get("future") == {"value": 3}


def test_transaction_rolls_back_and_logs_only_error_class(caplog):
    with pytest.raises(HTTPException) as failure, transaction() as store:
        store.put("trial", [1])
        raise ValueError("private-example-value")
    assert failure.value.status_code == 503
    assert "ValueError" in caplog.text and "private-example-value" not in caplog.text
    with transaction() as store:
        assert store.get("trial") is None


def test_private_snapshot_round_trip_and_conflict(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_Store_test")
    writes = []
    request = httpx.Request("GET", "https://example.org")

    def read(url, **kwargs):
        assert url.endswith("/railai/preview/live-v1.json?cache=0")
        assert kwargs["follow_redirects"] is False
        if not writes:
            return httpx.Response(404, request=request)
        return httpx.Response(
            200, content=writes[-1], headers={"etag": str(len(writes))}, request=request
        )

    def write(url, headers, params, content, **kwargs):
        assert headers["x-vercel-blob-access"] == "private"
        assert headers["x-allow-overwrite"] == ("1" if writes else "0")
        assert params["pathname"] == "railai/preview/live-v1.json"
        if writes and headers["x-if-match"] != str(len(writes)):
            return httpx.Response(412, request=request)
        writes.append(content)
        return httpx.Response(200, json={**params, "etag": str(len(writes))}, request=request)

    monkeypatch.setattr(httpx, "get", read)
    monkeypatch.setattr(httpx, "put", write)
    assert client.get("/api/live/storage").json() == {"storage": "private-blob", "verified": True}
    assert len(writes) == 1
    with pytest.raises(HTTPException) as conflict, transaction() as stale:
        stale.put("n", 1)
        with transaction() as other:
            other.put("n", 2)
    assert conflict.value.status_code == 503
    with transaction() as latest:
        assert latest.get("n") == 2
    assert len(writes) == 2
    with pytest.raises(HTTPException) as aborted, transaction() as stopped:
        stopped.put("n", 5)
        raise RuntimeError("rollback")
    assert aborted.value.status_code == 503
    assert len(writes) == 2
    writes.append(b'{"version":2,"rows":[]}')
    assert client.get("/api/live/storage").status_code == 503
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "invalid")
    assert client.get("/api/live/storage").status_code == 503
    assert len(writes) == 3
