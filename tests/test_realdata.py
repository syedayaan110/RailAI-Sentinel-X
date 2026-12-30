from __future__ import annotations

import zipfile

import pandas as pd
import pytest

from sentinelx.realdata import inspect_archive, model_status, predict_real_delay, train_archive


def _write_test_zip(path):
    rows = []
    for i in range(160):
        rows.append(
            {
                "Distance Between Stations (km)": 40 + i % 80,
                "Weather Conditions": ["Clear", "Rain"][i % 2],
                "Day of the Week": ["Monday", "Tuesday", "Friday"][i % 3],
                "Time of Day": ["Day", "Night"][i % 2],
                "Train Type": ["Express", "Passenger"][i % 2],
                "Historical Delay (min)": float((i * 7) % 90 - 5),
                "Route Congestion": ["Low", "High"][i % 2],
            }
        )
    df = pd.DataFrame(rows)
    # Duplicate rows are intentional and must remain accounted for.
    df = pd.concat([df, df.iloc[:4]], ignore_index=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("data/train_delay.csv", df.to_csv(index=False))
        zf.writestr("reference/README.txt", "Timetable notes, not delay labels.")


def test_archive_audit_lists_all_files_and_counts_rows(tmp_path):
    archive = tmp_path / "rail.zip"
    _write_test_zip(archive)
    manifest, candidate = inspect_archive(archive)
    assert manifest["archive_crc_validation"] == "passed_for_all_members"
    assert manifest["member_count"] == 2
    assert len(candidate) == 164
    assert any(x["status"] == "non_tabular_asset_or_document" for x in manifest["members"])


def test_training_preserves_duplicates_and_accounts_for_all_labelled_rows(tmp_path):
    archive = tmp_path / "rail.zip"
    _write_test_zip(archive)
    result = train_archive(archive, tmp_path)
    report = result["manifest"]
    assert (
        report["training"]["rows_accounted_for"] == report["row_accounting"]["valid_labelled_rows"]
    )
    assert report["training"]["duplicates_dropped"] == 0
    assert report["training"]["rows_test"] > 0
    assert (
        report["training"]["rows_fit"]
        + report["training"]["rows_calibration"]
        + report["training"]["rows_test"]
        == report["row_accounting"]["valid_labelled_rows"]
    )
    assert report["training"]["metrics"]["validation_scope"].startswith("untouched test holdout")
    assert report["training"]["metrics"]["corrected_interval_coverage"] is not None
    assert report["row_accounting"]["duplicate_rows_preserved"] >= 4
    model = tmp_path / "models" / "railai_delay_v6_2.joblib"
    assert model.is_file()
    status = model_status(model)
    assert status["status"] == "ready" and not status["synthetic_only"]
    for row in ({"weather": "Unseen", "distance_km": 61}, {}):
        result = predict_real_delay(row, model)
        prediction = result["prediction"]
        assert (
            prediction["delay_p10_min"]
            <= prediction["delay_p50_min"]
            <= prediction["delay_p90_min"]
        )
        assert result["model"]["dataset_sha256"] == status["dataset_sha256"]


def test_no_matching_target_schema_fails_closed(tmp_path):
    archive = tmp_path / "metadata.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("timetable.csv", "train_no,station,arrival\n123,ABC,10:00\n")
    with pytest.raises(ValueError, match="No CSV/TSV matched"):
        train_archive(archive, tmp_path)
    manifest_path = tmp_path / "reports" / "dataset_manifest.json"
    assert manifest_path.is_file()
    import json

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["training_status"] == "audit_complete_training_not_started"
    assert manifest["members"][0]["member"] == "timetable.csv"


def test_unsafe_archive_path_is_rejected(tmp_path):
    archive = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../escape.csv", "a,b\n1,2\n")
    with pytest.raises(ValueError, match="Unsafe archive paths"):
        inspect_archive(archive)


def test_corrupt_model_falls_back_without_exposing_path(tmp_path):
    model = tmp_path / "private-model.joblib"
    model.write_bytes(b"")
    status = model_status(model)
    assert status["status"] == "model_load_error"
    assert status["synthetic_only"] and str(model) not in str(status)


def test_data_inspection_cli_counts_rows(tmp_path, monkeypatch, capsys):
    import json

    from sentinelx.realdata import main

    archive = tmp_path / "rail.zip"
    _write_test_zip(archive)
    monkeypatch.setattr("sys.argv", ["sentinelx-data", "inspect", str(archive)])
    main()
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["valid_numeric_target_rows"] == 164


def test_readers_and_cli_inspect(tmp_path, monkeypatch, capsys):
    import sys

    from sentinelx import realdata

    path = tmp_path / "data.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("tables/", "")
        bundle.writestr("tables/context.tsv", "id\tname\n7\tcafé\n".encode("latin1"))
        bundle.writestr("tables/broken.csv", b"")
    manifest, _ = inspect_archive(path)
    assert manifest["members"][0]["columns"] == ["id", "name"]
    assert manifest["members"][1]["status"] == "read_error"
    with pytest.raises(ValueError, match="fully read"):
        train_archive(path, tmp_path)
    monkeypatch.setattr(sys, "argv", ["sentinelx-data", "inspect", str(path)])
    realdata.main()
    assert "archive_sha256" in capsys.readouterr().out
    monkeypatch.setattr(realdata, "MAX_ARCHIVE_MEMBERS", 1)
    with pytest.raises(ValueError, match="members"):
        inspect_archive(path)
    monkeypatch.setattr(realdata, "MAX_ARCHIVE_MEMBERS", 99)
    monkeypatch.setattr(realdata, "MAX_UNCOMPRESSED_BYTES", 1)
    with pytest.raises(ValueError, match="expands"):
        inspect_archive(path)


def test_training_input_failures(tmp_path):
    with pytest.raises(ValueError, match="readable"):
        inspect_archive(tmp_path / "missing.zip")
    with pytest.raises(ValueError, match="calibration_fraction"):
        train_archive(tmp_path / "missing.zip", tmp_path, 0.8)
