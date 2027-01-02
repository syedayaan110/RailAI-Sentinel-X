import hashlib
import json
from contextlib import contextmanager
from pathlib import Path

import httpx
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
    # Keep the published 7.0 Lalitpur walkthrough in sync with the bundled archive.
    assert route["end"] == "2026-09-01"
    assert stop["last"] == "2026-08-31"
    assert stop["windows"]["30"][:3] == [29, 18.21, 17.0]
    assert len(stop["records"]) == 6
    assert stop["records"][-1][:7] == ["2026-08-31", 702, 708, 703, 712, 6, 4]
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
    apk = client.get("/RailAI-7-Android.apk")
    assert apk.is_success and apk.content.startswith(b"PK")
    # Match the published v7.0.0 release, including the preview signature.
    digest = "293be519dc0adea6a36fcea741ecdc37a975d369f6e5aa41382d95f00f882f7a"
    assert hashlib.sha256(apk.content).hexdigest() == digest
    assert digest in Path("mobile/android/README.md").read_text(encoding="utf-8")
    assert json.loads(Path("src/sentinelx/bundle/model.json").read_text())["version"] == "7.0.0"


FIELDS = (
    "date,train_no,station_code,reported,halts_here,sch_arrival_date,"
    "sch_arrival,act_arrival_date,act_arrival,delay_arrival_min,seq,platform"
)
VISIT = "2026-03-01,12002,LAR,1,1,01 Mar 2026,11:42,01 Mar 2026,11:48,6,74,1"
DATES = "/api/v7/records?train=12002&station=lar&start=2026-03-01&end=2026-03-31"


@pytest.mark.parametrize(
    "source",
    [
        "",
        FIELDS.replace("station_code", "station_id") + "\n" + VISIT,
        FIELDS + ",seq\n" + VISIT + ",75",
        FIELDS + '\n"truncated',
        FIELDS + "\n" + VISIT + ",extra",
    ],
)
def test_unexpected_archive_format_is_reported(monkeypatch, source):
    monkeypatch.setattr(p, "source_csv", lambda _: source)
    result = client.get(DATES)
    assert result.status_code == 502
    assert result.json()["detail"] == "Source format changed"


def test_records_preserve_observations_and_remove_ambiguous_visits(monkeypatch):
    second = VISIT.replace("2026-03-01", "2026-03-02")
    rows = [
        FIELDS,
        VISIT,
        second,
        second,
        second,
        VISIT.replace(",74,", ",75,").replace("11:48", "not a time"),
        VISIT.replace(",74,", ",76,").replace(",6,76", ",nan,76"),
        VISIT.replace(",74,", ",77,").replace("2026-03-01", "2026-03-09"),
        VISIT.replace("LAR", "GWL"),
    ]
    monkeypatch.setattr(p, "source_csv", lambda _: "\n".join(rows))
    response = client.get(DATES)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2 and data["median"] == 6
    assert [item["day"] for item in data["items"]] == ["2026-03-09", "2026-03-01"]


def test_header_order_is_irrelevant_and_dates_are_inclusive(monkeypatch):
    source = "\n".join(",".join(reversed(row.split(","))) for row in [FIELDS, VISIT])
    monkeypatch.setattr(p, "source_csv", lambda _: source)
    result = client.get(DATES.replace("03-31", "03-01")).json()
    assert result["items"][0]["delay"] == 6


def test_archive_page_boundary_and_whole_selection_median(monkeypatch):
    rows = [VISIT.replace("2026-03-01", f"2026-03-{day:02}") for day in range(1, 22)]
    monkeypatch.setattr(p, "source_csv", lambda _: "\n".join([FIELDS, *rows]))
    first = client.get(DATES).json()
    second = client.get(DATES + "&page=2").json()
    assert len(first["items"]) == 20
    assert second["total"] == 21 and second["median"] == first["median"] == 6
    assert [item["day"] for item in second["items"]] == ["2026-03-01"]


@pytest.mark.parametrize("fault", ["order", "radius", "prediction", "missing"])
def test_invalid_model_is_unavailable(tmp_path, monkeypatch, fault):
    model = json.loads((p.BUNDLE / "model.json").read_text())
    if fault == "order":
        model["features"].reverse()
    elif fault == "radius":
        model["radius"] = -1
    elif fault == "prediction":
        model["checks"][0][1] += 1
    else:
        del model["version"]
    (tmp_path / "model.json").write_text(json.dumps(model))
    monkeypatch.setattr(p, "BUNDLE", tmp_path)
    p.trained.cache_clear()
    try:
        assert client.get("/api/v7/model").status_code == 503
    finally:
        p.trained.cache_clear()


@pytest.mark.parametrize(
    ("status", "payload", "expected"),
    [
        (404, b"", 404),
        (500, b"", 503),
        (200, b"wrong,header", 502),
        (200, b"\xff", 502),
        (200, b"x" * 401, 413),
    ],
)
def test_failed_download_is_not_cached(monkeypatch, status, payload, expected):
    good = (FIELDS + "\n" + VISIT).encode("utf-8-sig")
    responses = iter([(status, payload), (200, good)])

    @contextmanager
    def stream(method, url, **kwargs):
        code, body = next(responses)
        yield httpx.Response(code, content=body, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "stream", stream)
    monkeypatch.setattr(p, "MAX_ARCHIVE_BYTES", 400)
    p.source_csv.cache_clear()
    try:
        assert client.get(DATES).status_code == expected
        assert client.get(DATES).json()["total"] == 1
        assert client.get(DATES).json()["total"] == 1
    finally:
        p.source_csv.cache_clear()


def test_selection_cache_is_bounded_and_scoped_to_source_and_dates(monkeypatch):
    p._selection.cache_clear()
    data = FIELDS + "\n" + VISIT
    monkeypatch.setattr(p, "source_csv", lambda _: data)
    assert client.get(DATES).json()["total"] == 1
    assert client.get(DATES + "&page=2").json()["total"] == 1
    assert p._selection.cache_info().hits == 1
    assert client.get(DATES.replace("start=2026-03-01", "start=2026-03-02")).json()["total"] == 0
    assert client.get(DATES).json()["total"] == 1
    data = data.replace("LAR", "GWL")
    assert client.get(DATES).json()["total"] == 0
    assert p._selection.cache_info().currsize == 1


@pytest.mark.parametrize("bad", [[-1, 2, 3, 4], [0, 1, 2], [0, 1, 2, float("nan")]])
def test_unvisited_tree_branches_are_validated(bad):
    model = dict(p.trained(), trees=[[0, 1000000, 0, bad]])
    with pytest.raises(ValueError):
        p._validate_estimator(model)


def test_benchmark_uses_reservations_and_nonoverlapping_date_ranges():
    import pandas as pd

    from training.benchmark import cohorts, features

    rows = [
        dict.fromkeys(features, 1)
        | dict(train_no=train, date=day, seq=1, station_code="LAR", arr=2.0)
        for train in ("12002", "12003")
        for day in ("2024-12-31", "2025-01-01", "2025-10-01", "2026-01-01")
    ]
    frame = pd.DataFrame(rows)
    fit, valid, calibration, test, held = cohorts(frame)
    assert all(list(group.train_no) == ["12003"] for group in (fit, valid, calibration))
    assert fit.date.max() < valid.date.min() < calibration.date.min() < test.date.min()
    assert len(test) == 2 and held.loc[test.index].sum() == 1
    with pytest.raises(ValueError, match="Duplicate"):
        cohorts(pd.concat([frame, frame.iloc[[0]]], ignore_index=True))
    with pytest.raises(ValueError, match="non-finite"):
        cohorts(frame.assign(arr=float("inf")))
    with pytest.raises(ValueError, match="cohorts"):
        cohorts(frame[frame.date < "2026-01-01"])


def test_recent_baselines_only_join_the_same_origin_day():
    from training.benchmark import archive_baselines

    records = [
        ["2026-01-01", 90, 95, 100, 110, 5],
        ["2026-01-02", 90, 91, 100, 102, 1],
    ]
    arrivals = [
        ["2026-01-01", 120, 125, None, None, 5],
        ["2026-01-02", 120, 121, None, None, 1],
        ["2026-01-03", 120, 175, None, None, 55],
    ]
    stops = {
        "A": {"seq": 1, "prev": None, "records": records},
        "B": {"seq": 2, "prev": "A", "records": arrivals},
    }
    report = archive_baselines({"12002": {"stops": stops}})
    assert report["pairs"] == 2
    assert report["baselines"]["half_delay"]["mae"] == 0
    assert report["baselines"]["persistence"]["mae"] == 3


@pytest.mark.parametrize("elapsed", [0, 1, 2.25, 5, 59, 60])
def test_halt_histogram_matches_individual_observations(elapsed, monkeypatch):
    dwell = {"1": 1, "2": 9, "4": 17, "6": 3, "60": 14}
    stop = {"stops": {"LAR": {"dwell": dwell}}}
    monkeypatch.setattr(p, "history", lambda *_: stop)
    result = p.halt("12002", "lar", elapsed)
    values = sorted(
        int(m) - elapsed for m, count in dwell.items() if int(m) > elapsed for _ in range(count)
    )
    assert result["count"] == len(values)
    if len(values) < 15:
        assert result["remaining"] is None
    else:
        assert result["remaining"] == [values[int((len(values) - 1) * q)] for q in (0.1, 0.5, 0.9)]
        assert result["resume_2min"] == round(sum(v <= 2 for v in values) / len(values), 3)


@pytest.mark.parametrize("reader", [p.names, p.archives])
def test_missing_stations_and_archives_return_service_errors(reader, tmp_path, monkeypatch):
    monkeypatch.setattr(p, "BUNDLE", tmp_path)
    reader.cache_clear()
    with pytest.raises(p.HTTPException) as exc:
        reader()
    assert exc.value.status_code == 503
    assert str(tmp_path) not in exc.value.detail


def test_prediction_requires_a_complete_and_plausible_segment():
    from types import SimpleNamespace

    now = p.datetime.fromisoformat("2026-01-02T10:00:00+05:30")
    origin = SimpleNamespace(
        isHalt=True,
        status="departed",
        provenance="observed",
        scheduledDeparture=now,
        actualDeparture=now,
        distance=100,
    )
    next_stop = SimpleNamespace(
        isHalt=True, status="upcoming", scheduledArrival=now + p.timedelta(minutes=45), distance=130
    )
    trip = SimpleNamespace(
        status="running", exceptions=[], lastUpdatedAt=now, route=[next_stop], startDate=now.date()
    )
    assert p.next_prediction(trip, True) is None
    trip.route.insert(0, origin)
    for distance in (None, 95, 400):
        next_stop.distance = distance
        assert p.next_prediction(trip, True) is None
    next_stop.distance = 130
    trip.lastUpdatedAt = now + p.timedelta(hours=6)
    assert p.next_prediction(trip, True) is None


def test_platform_signal_distinguishes_sparse_split_and_consistent_histories():
    from sentinelx.passenger import platform_signal

    for n, counts, status, leader in [
        (19, {"1": 19}, "limited", None),
        (100, {"1": 51, "2": 49}, "mixed", None),
        (40, {"2": 36, "3": 4}, "consistent", "2"),
    ]:
        item = platform_signal({"pf_count": n, "platforms": counts})
        assert (item["status"], item["favorite"]) == (status, leader)
    result = client.get("/api/v7/platform?train=12002&station=LAR").json()
    assert result["ranked"] == sorted(result["ranked"], key=lambda row: -row["count"])


def test_indexed_search_obeys_direction_and_preserves_cached_routes():
    forward = p.search("ndls", "BPL")["matches"]
    assert forward
    for match in forward:
        assert match["via"].index("NDLS") < match["via"].index("BPL")
    first = p.search("12002", "")["matches"][0]
    first["via"].clear()
    again = p.search("12002", "")["matches"][0]
    assert again["via"][0] == "NDLS"
    assert not p.search("12002", "nonsense-stop")["matches"]
    assert p.search("shatabdi", "BPL")["matches"]
    assert p.search("delhi", "")["matches"]
    assert p.search("shatbdi", "")["matches"]
    assert p._search_index.cache_info().hits > 0


def test_archive_route_separates_station_pair_from_destination_in_train_name():
    matches = p.search(" New  Delhi ", "Bhopal", route_only=True)["matches"]
    assert any(m["number"] == "12002" for m in matches)
    assert all(m["number"] != "12625" for m in matches)
    for m in matches:
        a, b = m["segment"]
        assert m["via"].index(a) < m["via"].index(b)
        assert "new delhi" in p.names()[a].lower()
        assert "bhopal" in p.names()[b].lower()
    assert not p.search("Shatabdi", "BPL", route_only=True)["matches"]
    assert p.search("Shatabdi", "BPL")["matches"]
    assert not p.search("NDLS", "NDLS", route_only=True)["matches"]
    assert not p.search("NDLS", "", route_only=True)["matches"]
    assert not any(m["number"] == "12003" for m in p.search("Delhi", "Lucknow")["matches"])


def test_route_search_shows_exact_codes_in_both_directions():
    for origin, dest in (("NDLS", "BPL"), ("BPL", "NDLS")):
        matches = client.get(
            "/api/v7/search", params={"q": origin, "destination": dest, "route_only": "true"}
        ).json()["matches"]
        assert matches
        assert all(m["segment"] == [origin, dest] for m in matches)
    assert client.get("/tracker/trip.js").status_code == 200
    assert '"trip.js"' in client.get("/sw.js").text
