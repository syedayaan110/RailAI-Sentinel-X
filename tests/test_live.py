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
    data["train"] = {
        "type": "Express",
        "runDays": ["mon", "tue"],
        "returnTrain": "01234",
        "coachPosition": "ENG-S1-S2",
        "private": "server-only-test",
    }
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
    assert result.json()["trip"]["train"] == {
        "type": "Express",
        "runDays": ["mon", "tue"],
        "returnTrain": "01234",
        "coachPosition": "ENG-S1-S2",
    }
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
        assert kwargs["headers"]["Accept-Encoding"] == "identity"
        assert kwargs["headers"]["Cache-Control"] == "no-cache"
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


def test_versioned_live_policy_and_validation():
    for prefix in ["/api/live", "/api/v7/live"]:
        config = client.get(prefix + "/config")
        assert config.headers["cache-control"] == "private, no-store"
        assert config.json()["refresh_seconds"] == 300
        assert client.get(prefix + "/accuracy").json()["recent_count"] == 0
        url = prefix + "/track"
        assert (
            client.post(url, json=query, headers={"Sec-Fetch-Site": "cross-site"}).status_code
            == 403
        )
        assert client.post(url, content="test").status_code == 415
        assert client.post(url, json={"number": "x" * 2100}).status_code == 413
        invalid = client.post(url, json={"number": "private-value"})
        assert invalid.status_code == 422 and "private-value" not in invalid.text
        assert client.post(url, json={**query, "start": "2020-01-01"}).status_code == 422
    assert "/api/v7/live/accuracy" in app.openapi()["paths"]


def test_recent_performance_can_suspend_a_lifetime_winner():
    with transaction() as store:
        store.put(
            "model",
            {
                "count": 200,
                "model_error": 300,
                "base_error": 1200,
                "recent": [[1, 4]] * 50,
                "private": "never-display",
            },
        )
    result = client.get("/api/v7/live/accuracy")
    assert "never-display" not in result.text
    report = result.json()
    assert report["candidate_mae"] < report["baseline_mae"]
    assert report["recent_candidate_mae"] == 4 and not report["enabled"]


def test_cached_report_cannot_extend_freshness():
    now = datetime.now(live.IST)
    data = trip(now)
    data.lastUpdatedAt = now - timedelta(minutes=16)
    data.route[0].forecast = {"eta": now.isoformat()}
    with transaction() as state:
        state.put(
            "trip:12002:None",
            {
                "trip": data.model_dump(mode="json"),
                "learning": {"fresh": True},
                "arrival_model": {"eta": now.isoformat()},
            },
            90,
        )
    cached = client.post("/api/v7/live/track", json=query).json()
    assert cached["cached"] and not cached["learning"]["fresh"]
    assert not cached["arrival_model"] and not cached["trip"]["route"][0]["forecast"]


def test_unusable_predictions_and_order():
    now = datetime.now(live.IST)
    t = trip(now)
    s = t.route[0]
    second = s.model_copy(update={"sequence": 7, "actualArrival": now + timedelta(minutes=12)})
    t.route.append(second)
    update(t, now)
    assert s.forecast and second.forecast is None
    s.provenance = "scheduled"
    t.delayMinutes = None
    s.forecast = None
    update(t, now)
    assert s.forecast is None
    s.provenance = "observed"
    update(t, now)
    assert s.forecast is None


@pytest.mark.parametrize("case", ["mismatch", "failed", "timeout", "coordinates"])
def test_reject_bad_feed(monkeypatch, case):
    today = datetime.now(live.IST).date()

    def bad(url, params, **kwargs):
        assert params["date"] == str(today)
        if case == "timeout":
            raise httpx.TimeoutException("private")
        data = trip(datetime.now(live.IST)).model_dump(mode="json")
        if case == "mismatch":
            data["trainNumber"] = "99999"
        if case == "coordinates":
            data["geometry"] = {"coordinates": [[100, 80]]}
        return httpx.Response(
            200, json={"success": case != "failed", "data": data}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", bad)
    response = client.post(track, json=dict(query, start=str(today)))
    assert response.status_code == (504 if case == "timeout" else 502)


def test_broken_storage_marker():
    with transaction() as state:
        state.put("schema", 42)
    assert client.get("/api/live/storage").status_code == 503


def test_storage_http_failure_redacts_response_and_url(monkeypatch, caplog):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_Store_test")

    def blocked(*args, **kwargs):
        return httpx.Response(
            403,
            text="token private-body",
            request=httpx.Request("GET", "https://example.org/private-url"),
        )

    monkeypatch.setattr(httpx, "get", blocked)
    result = client.get("/api/live/storage")
    assert result.status_code == 503
    assert "Tracking storage read failed (HTTP 403)" in caplog.text
    assert "private-body" not in result.text + caplog.text
    assert "private-url" not in result.text + caplog.text


@pytest.mark.parametrize("changed", [True, False])
def test_weak_snapshot_tag_requires_matching_store_metadata(monkeypatch, changed):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_Store_test")
    name = "railai/preview/live-v1.json"
    writes = []

    def read(url, **kwargs):
        request = httpx.Request("GET", url)
        if url == "https://vercel.com/api/blob":
            assert kwargs["params"] == {"url": name}
            return httpx.Response(
                200, request=request, json={"pathname": name, "etag": '"b"' if changed else '"a"'}
            )
        return httpx.Response(
            200,
            request=request,
            headers={"etag": 'W/"a"'},
            json={"version": 1, "rows": [["schema", "1", None]]},
        )

    def write(url, headers, **kwargs):
        assert headers["x-if-match"] == '"a"'
        writes.append(1)
        return httpx.Response(
            200, request=httpx.Request("PUT", url), json={"pathname": name, "etag": '"c"'}
        )

    monkeypatch.setattr(httpx, "get", read)
    monkeypatch.setattr(httpx, "put", write)
    if changed:
        with pytest.raises(HTTPException), transaction() as state:
            state.put("test", 1)
        assert not writes
    else:
        with transaction() as state:
            assert state.get("schema") == 1
            state.put("test", 1)
        assert len(writes) == 1


def test_unusable_optional_service_fields_leave_the_report_intact():
    data = json.loads(sample.read_text())["trip"]
    assert live.Trip.model_validate(data | {"train": False}).train is None
    service = live.Trip.model_validate(
        data | {"train": {"type": "Express", "runDays": "unknown", "returnTrain": "bad"}}
    ).train
    assert service and service.type == "Express" and service.runDays is None
    assert service.returnTrain is None
    assert live.Trip.model_validate(data | {"train": service}).train == service


names = "/api/v7/live/names"


def test_name_resolver_projects_caches_and_shares_quota(monkeypatch):
    calls = []

    def get(url, params, headers, timeout):
        calls.append(url)
        assert url == "https://api.railradar.in/v1/lookup/search/trains"
        assert params == {"q": "kerala express", "limit": 12, "lang": "en"}
        assert headers["Authorization"] == "Bearer server-only-test"
        train = {
            "number": "01234",
            "name": " Kerala Express ",
            "sourceName": "New Delhi",
            "dest": "TVC",
            "secret": "server-only-test",
        }
        data = [
            train,
            train,
            None,
            {},
            {"number": "12345", "name": " "},
            {"number": 12345, "name": "Another"},
            {"number": "123x5", "name": "Invalid"},
        ]
        return httpx.Response(
            200, json={"success": True, "data": data}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", get)
    response = client.post(names, json={"name": " Kerala    Express "})
    assert response.status_code == 200
    assert response.json() == {
        "cached": False,
        "matches": [
            {
                "number": "01234",
                "name": "Kerala Express",
                "from_name": "New Delhi",
                "to_name": "TVC",
            },
            {"number": "12345", "name": "Another", "from_name": "", "to_name": ""},
        ],
    }
    assert client.post("/api/live/names", json={"name": "kerala express"}).json()["cached"]
    assert len(calls) == 1
    with transaction() as state:
        assert len(state.get("requests")) == 1
    monkeypatch.setattr(live, "REQUEST_LIMIT", 1)
    assert client.post(track, json=query).status_code == 429


@pytest.mark.parametrize(("status", "expected"), [(429, 429), (200, 502), (503, 502), (0, 502)])
def test_directory_outages(monkeypatch, status, expected):
    calls = []

    def get(url, **kwargs):
        calls.append(url)
        if not status:
            raise httpx.TimeoutException("server-only-test")
        return httpx.Response(
            status,
            json={"success": True, "data": {"error": "server-only-test"}},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx, "get", get)
    for _ in range(2):
        response = client.post(names, json={"name": "Rajdhani"})
        assert response.status_code == expected
        assert "server-only-test" not in response.text
    assert len(calls) == 1


def test_directory_input_and_unconfigured():
    for name in ["", "ab", " - - ", "Kerala 1234567890", "user@example.com", "A" * 77]:
        assert client.post(names, json={"name": name}).status_code == 422
    assert client.post(names, json={"name": "Kerala", "token": "any"}).status_code == 422
    body = {"name": "केरल एक्सप्रेस"}
    assert (
        client.post(names, json=body, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("RAILRADAR_API_KEY")
        assert client.post(names, json=body).status_code == 503


def test_undated_and_dated_snapshots_share_one_payload(monkeypatch):
    now = datetime.now(live.IST)
    report = trip(now)
    monkeypatch.setattr(live, "fetch_trip", lambda *_: report)
    first = client.post(track, json=query).json()
    with transaction() as state:
        key = f"trip:12002:{report.startDate}"
        assert state.get("trip:12002:None") == {"run_key": key}
        assert state.get(key)["trip"] == first["trip"]
        assert len(state.get("requests")) == 1
        state.put(
            key, {**first, "arrival_model": {"eta": (now - timedelta(minutes=1)).isoformat()}}, 300
        )
    for body in (query, dict(query, start=str(report.startDate))):
        again = client.post(track, json=body).json()
        assert again["cached"] and again["learning"]["fresh"] and again["arrival_model"] is None
        assert again["trip"] == first["trip"]
    with transaction() as state:
        assert len(state.get("requests")) == 1
        state.put(key, {}, ttl=0)
    assert not client.post(track, json=query).json()["cached"]


def test_inactive_services_skip_solving(monkeypatch):
    now = datetime.now(live.IST)
    t = trip(now)

    def unexpected(*args):
        raise AssertionError("Inactive trains do not need forecast weights")

    monkeypatch.setattr("numpy.linalg.solve", unexpected)
    for status in ("not-started", "cancelled", "completed"):
        t.status = status
        update(t, now)
        assert not t.route[0].forecast
