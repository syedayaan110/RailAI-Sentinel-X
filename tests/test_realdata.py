from __future__ import annotations

import zipfile

import pandas as pd
import pytest

from sentinelx.realdata import inspect_archive, train_archive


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
    assert (tmp_path / "models" / "railai_delay_v6_2.joblib").is_file()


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
