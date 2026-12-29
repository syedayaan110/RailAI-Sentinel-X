"""Auditable training from user-provided railway ZIP archives.

The first supported supervised schema is the labelled seven-column schema already
documented by this project. Other CSV members are audited and reported, but they
are not misused as delay labels merely because they are in the same ZIP.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import zipfile
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit

VERSION = "6.2.0"
SEED = 42
CHUNK_SIZE = 50_000
MAX_UNCOMPRESSED_BYTES = 8 * 1024**3
MAX_ARCHIVE_MEMBERS = 20_000

CORE = {
    "distance_km": (
        "distance between stations (km)",
        "distance_km",
        "distance km",
        "distance (km)",
    ),
    "weather": ("weather conditions", "weather", "weather condition"),
    "day_of_week": ("day of the week", "day of week", "day", "weekday"),
    "time_of_day": ("time of day", "time", "time period"),
    "train_type": ("train type", "service type", "train category"),
    "route_congestion": ("route congestion", "congestion", "route traffic"),
    "delay_min": (
        "historical delay (min)",
        "delay minutes",
        "delay (min)",
        "delay_min",
        "delay_minutes",
        "historical delay",
    ),
}
REQUIRED = tuple(CORE)
STRUCTURED_UNSUPPORTED = {
    ".parquet",
    ".pq",
    ".json",
    ".jsonl",
    ".ndjson",
    ".xlsx",
    ".xls",
    ".feather",
    ".orc",
    ".zip",
    ".gz",
    ".7z",
    ".rar",
}


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def canonical_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value).strip().casefold())


ALIAS_TO_CANONICAL = {alias: canonical for canonical, aliases in CORE.items() for alias in aliases}


def canonical_columns(columns: list[Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for original in columns:
        key = canonical_header(original)
        canonical = ALIAS_TO_CANONICAL.get(key)
        if canonical:
            if canonical in mapping:
                raise ValueError(
                    f"Multiple source columns map to {canonical}: "
                    f"{mapping[canonical]} and {original}"
                )
            mapping[canonical] = str(original)
    return mapping


def _safe_member(name: str) -> bool:
    normalized = name.replace("\\", "/")
    path = PurePosixPath(normalized)
    return not (
        normalized.startswith("/")
        or path.is_absolute()
        or any(part in ("..", "") for part in path.parts)
        or re.match(r"^[A-Za-z]:", normalized)
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _separator_for(name: str, sample: str) -> str:
    if Path(name).suffix.casefold() in {".tsv", ".tab"}:
        return "\t"
    try:
        return csv.Sniffer().sniff(sample[:65_536], delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _csv_chunks(archive: zipfile.ZipFile, member: str):
    with archive.open(member, "r") as raw:
        sample = raw.read(65_536)
        try:
            sample_text = sample.decode("utf-8-sig")
            encoding = "utf-8-sig"
        except UnicodeDecodeError:
            sample_text = sample.decode("latin-1")
            encoding = "latin-1"
        separator = _separator_for(member, sample_text)
        raw.seek(0)
        yield from pd.read_csv(
            raw,
            sep=separator,
            encoding=encoding,
            chunksize=CHUNK_SIZE,
            low_memory=False,
            on_bad_lines="error",
        )


def inspect_archive(zip_path: str | Path) -> tuple[dict[str, Any], pd.DataFrame]:
    """Read every tabular CSV/TSV member in chunks; audit all other members."""
    path = Path(zip_path)
    if not path.is_file() or not zipfile.is_zipfile(path):
        raise ValueError(f"Not a readable ZIP archive: {path}")
    archive_hash = _sha256(path)
    records: list[pd.DataFrame] = []
    members: list[dict[str, Any]] = []
    structured_unsupported: list[str] = []
    total_uncompressed = 0
    total_tabular_rows = 0
    total_label_rows = 0
    total_missing_target = 0

    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_ARCHIVE_MEMBERS:
            raise ValueError(f"Archive has {len(infos)} members; limit is {MAX_ARCHIVE_MEMBERS}.")
        total_uncompressed = sum(item.file_size for item in infos)
        if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
            raise ValueError("Archive expands beyond the configured 8 GiB safety limit.")
        unsafe = [
            item.filename for item in infos if not item.is_dir() and not _safe_member(item.filename)
        ]
        if unsafe:
            raise ValueError(
                f"Unsafe archive paths found; refusing extraction/processing: {unsafe[:10]}"
            )
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError(f"ZIP CRC validation failed for member: {corrupt}")

        for info in infos:
            if info.is_dir():
                continue
            suffix = Path(info.filename).suffix.casefold()
            entry: dict[str, Any] = {
                "member": info.filename,
                "compressed_bytes": info.compress_size,
                "uncompressed_bytes": info.file_size,
                "crc32": f"{info.CRC:08x}",
                "status": "listed_not_training_data",
            }
            if suffix in STRUCTURED_UNSUPPORTED:
                structured_unsupported.append(info.filename)
                entry["status"] = "unsupported_structured_format"
                members.append(entry)
                continue
            if suffix not in {".csv", ".tsv", ".tab"}:
                entry["status"] = "non_tabular_asset_or_document"
                members.append(entry)
                continue

            rows = 0
            missing_target = 0
            matched = False
            original_columns: list[str] = []
            per_column_missing: Counter[str] = Counter()
            errors: list[str] = []
            try:
                for chunk in _csv_chunks(archive, info.filename):
                    if not original_columns:
                        original_columns = [str(c) for c in chunk.columns]
                        colmap = canonical_columns(original_columns)
                        matched = all(key in colmap for key in REQUIRED)
                    rows += len(chunk)
                    total_tabular_rows += len(chunk)
                    for col in chunk.columns:
                        per_column_missing[str(col)] += int(chunk[col].isna().sum())
                    if matched:
                        normalized = pd.DataFrame(
                            {key: chunk[source].copy() for key, source in colmap.items()}
                        )
                        normalized["distance_km"] = pd.to_numeric(
                            normalized["distance_km"], errors="coerce"
                        )
                        normalized["delay_min"] = pd.to_numeric(
                            normalized["delay_min"], errors="coerce"
                        )
                        missing_target += int(normalized["delay_min"].isna().sum())
                        normalized["_source_member"] = info.filename
                        records.append(normalized)
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
                entry["status"] = "read_error"
                entry["errors"] = errors
            else:
                entry["status"] = "labelled_delay_candidate" if matched else "audited_context_only"
            entry.update(
                {
                    "parsed_rows": rows,
                    "schema_matches_primary_delay": matched,
                    "columns": original_columns,
                    "missing_by_column": dict(per_column_missing),
                    "missing_or_non_numeric_target_rows": missing_target,
                }
            )
            total_missing_target += missing_target
            members.append(entry)

    candidate = pd.concat(records, ignore_index=True) if records else pd.DataFrame()
    if not candidate.empty:
        total_label_rows = int(candidate["delay_min"].notna().sum())

    manifest = {
        "project_version": VERSION,
        "created_at_utc": utc_now(),
        "archive_name": path.name,
        "archive_bytes": path.stat().st_size,
        "archive_sha256": archive_hash,
        "archive_crc_validation": "passed_for_all_members",
        "member_count": len([x for x in infos if not x.is_dir()]),
        "total_uncompressed_bytes": total_uncompressed,
        "tabular_rows_parsed": total_tabular_rows,
        "labelled_candidate_rows": int(len(candidate)),
        "valid_numeric_target_rows": total_label_rows,
        "missing_or_non_numeric_target_rows": total_missing_target,
        "exact_duplicates_preserved": True,
        "unsupported_structured_members": structured_unsupported,
        "members": members,
        "training_schema": list(REQUIRED),
        "training_scope_note": (
            "Only CSV/TSV members matching the documented labelled "
            "delay schema are supervised targets. "
            "Timetables, metadata, images and other files "
            "are retained in this manifest and are not "
            "mistaken for observed delay labels."
        ),
    }
    return manifest, candidate


def _clean_labeled_rows(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    input_rows = int(len(frame))
    missing_target = int(frame["delay_min"].isna().sum())
    data = frame.loc[frame["delay_min"].notna(), list(REQUIRED) + ["_source_member"]].copy()
    data["delay_min"] = pd.to_numeric(data["delay_min"], errors="coerce")
    invalid_target = int(data["delay_min"].isna().sum())
    data = data.loc[data["delay_min"].notna()].copy()
    data["distance_km"] = pd.to_numeric(data["distance_km"], errors="coerce")
    negative_distance = int((data["distance_km"] < 0).fillna(False).sum())
    data.loc[data["distance_km"] < 0, "distance_km"] = np.nan
    distance_median = (
        float(data["distance_km"].median()) if data["distance_km"].notna().any() else 0.0
    )
    data["distance_km"] = data["distance_km"].fillna(distance_median)
    category_columns = ["weather", "day_of_week", "time_of_day", "train_type", "route_congestion"]
    for col in category_columns:
        data[col] = data[col].astype("string").str.strip()
        data[col] = data[col].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "<NA>": pd.NA})
        data[col] = data[col].fillna("Unknown").astype(str)
    # Duplicate rows remain separate observations; no deduplication/compression is performed.
    duplicate_rows = int(data.duplicated(subset=list(REQUIRED)).sum())
    accounting = {
        "candidate_rows": input_rows,
        "valid_labelled_rows": int(len(data)),
        "missing_or_non_numeric_target_rows_excluded": missing_target + invalid_target,
        "negative_distance_rows_imputed_not_dropped": negative_distance,
        "duplicate_rows_preserved": duplicate_rows,
        "distance_median_for_missing_values": distance_median,
        "delay_min": float(data["delay_min"].min()) if len(data) else None,
        "delay_median": float(data["delay_min"].median()) if len(data) else None,
        "delay_max": float(data["delay_min"].max()) if len(data) else None,
        "source_member_rows": {
            str(k): int(v) for k, v in data["_source_member"].value_counts().items()
        },
    }
    return data.reset_index(drop=True), accounting


def _make_categories(frame: pd.DataFrame) -> dict[str, list[str]]:
    cats: dict[str, list[str]] = {}
    for col in ("weather", "day_of_week", "time_of_day", "train_type", "route_congestion"):
        top = frame[col].value_counts(dropna=False).head(254).index.astype(str).tolist()
        cats[col] = top + ["__OTHER__"]
    return cats


def _encode(
    frame: pd.DataFrame, categories: dict[str, list[str]], distance_median: float
) -> np.ndarray:
    out = np.empty((len(frame), 6), dtype=np.float64)
    distance = pd.to_numeric(frame["distance_km"], errors="coerce").fillna(distance_median)
    out[:, 0] = distance.to_numpy(dtype=np.float64)
    for index, col in enumerate(
        ("weather", "day_of_week", "time_of_day", "train_type", "route_congestion"), start=1
    ):
        allowed = set(categories[col][:-1])
        values = frame[col].astype("string").fillna("Unknown").astype(str)
        values = values.where(values.isin(allowed), "__OTHER__")
        mapping = {value: i for i, value in enumerate(categories[col])}
        out[:, index] = values.map(mapping).fillna(mapping["__OTHER__"]).to_numpy(dtype=np.float64)
    return out


def train_archive(
    zip_path: str | Path,
    output_dir: str | Path = ".",
    calibration_fraction: float = 0.20,
    seed: int = SEED,
) -> dict[str, Any]:
    """Train P10/P50/P90 estimators and conformal interval from all valid labelled rows."""
    if not 0.10 <= calibration_fraction <= 0.35:
        raise ValueError("calibration_fraction must be in [0.10, 0.35]")
    manifest, candidate = inspect_archive(zip_path)
    out = Path(output_dir)
    reports_dir = out / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = reports_dir / "dataset_manifest.json"
    manifest["training_status"] = "audit_complete_training_not_started"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    read_errors = [m["member"] for m in manifest["members"] if m.get("status") == "read_error"]
    if read_errors:
        raise ValueError(
            "One or more tabular archive members could not be fully read: "
            + ", ".join(read_errors[:10])
        )
    if manifest["unsupported_structured_members"]:
        raise ValueError(
            "Archive contains structured formats that this run has not parsed: "
            + ", ".join(manifest["unsupported_structured_members"][:10])
        )
    if candidate.empty:
        schemas = [
            f"{m['member']}: {m.get('columns', [])}"
            for m in manifest["members"]
            if m.get("status") == "audited_context_only"
        ]
        raise ValueError(
            "No CSV/TSV matched the documented labelled delay schema. Nothing was trained. "
            "See reports/dataset_manifest.json for inspected columns. " + " | ".join(schemas[:5])
        )
    cleaned, accounting = _clean_labeled_rows(candidate)
    if len(cleaned) < 50:
        raise ValueError(f"Only {len(cleaned)} valid target rows; at least 50 are required.")
    if cleaned["delay_min"].nunique() < 2:
        raise ValueError(
            "The target has fewer than two distinct values; regression training is not meaningful."
        )

    # Reserve a holdout before calibration. Keep exact duplicates together.
    row_hash = pd.util.hash_pandas_object(cleaned[list(REQUIRED)], index=False).to_numpy()
    unique_groups = pd.Series(row_hash).factorize()[0]
    if len(np.unique(unique_groups)) < 8:
        raise ValueError(
            "Too few distinct feature/target groups to create fit, calibration and test partitions."
        )

    test_fraction = 0.15
    outer_splitter = GroupShuffleSplit(n_splits=1, test_size=test_fraction, random_state=seed)
    fit_cal_idx, test_idx = next(
        outer_splitter.split(
            np.zeros(len(cleaned)), cleaned["delay_min"].to_numpy(), groups=unique_groups
        )
    )
    # calibration_fraction is a fraction of all labelled rows, not of the remainder.
    calibration_within_fit_cal = calibration_fraction / (1.0 - test_fraction)
    inner_splitter = GroupShuffleSplit(
        n_splits=1, test_size=calibration_within_fit_cal, random_state=seed + 1
    )
    fit_relative, calibration_relative = next(
        inner_splitter.split(
            np.zeros(len(fit_cal_idx)),
            cleaned.iloc[fit_cal_idx]["delay_min"].to_numpy(),
            groups=unique_groups[fit_cal_idx],
        )
    )
    train_idx = np.asarray(fit_cal_idx[fit_relative], dtype=int)
    calibration_idx = np.asarray(fit_cal_idx[calibration_relative], dtype=int)
    test_idx = np.asarray(test_idx, dtype=int)

    group_sets = [
        set(unique_groups[train_idx]),
        set(unique_groups[calibration_idx]),
        set(unique_groups[test_idx]),
    ]
    if (
        group_sets[0].intersection(group_sets[1])
        or group_sets[0].intersection(group_sets[2])
        or group_sets[1].intersection(group_sets[2])
    ):
        raise RuntimeError(
            "Duplicate-group leakage detected across fit/calibration/test partitions."
        )

    train = cleaned.iloc[train_idx]
    calibration = cleaned.iloc[calibration_idx]
    test = cleaned.iloc[test_idx]
    # Fit preprocessing metadata on fit rows only; the untouched test set cannot influence it.
    categories = _make_categories(train)
    distance_median = (
        float(pd.to_numeric(train["distance_km"], errors="coerce").median())
        if pd.to_numeric(train["distance_km"], errors="coerce").notna().any()
        else 0.0
    )
    X_train = _encode(train, categories, distance_median)
    X_cal = _encode(calibration, categories, distance_median)
    X_test = _encode(test, categories, distance_median)
    y_train = train["delay_min"].to_numpy(dtype=np.float64)
    y_cal = calibration["delay_min"].to_numpy(dtype=np.float64)
    y_test = test["delay_min"].to_numpy(dtype=np.float64)
    categorical_mask = [False, True, True, True, True, True]
    models: dict[float, HistGradientBoostingRegressor] = {}
    for quantile in (0.10, 0.50, 0.90):
        estimator = HistGradientBoostingRegressor(
            loss="quantile",
            quantile=quantile,
            max_iter=100,
            max_leaf_nodes=23,
            learning_rate=0.07,
            l2_regularization=2.0,
            max_bins=255,
            categorical_features=categorical_mask,
            random_state=seed,
        )
        estimator.fit(X_train, y_train)
        models[quantile] = estimator

    # The calibration partition determines the conformal correction.
    cal_p10 = models[0.10].predict(X_cal)
    cal_p50 = models[0.50].predict(X_cal)
    cal_p90 = models[0.90].predict(X_cal)
    cal_p10 = np.minimum(cal_p10, cal_p50)
    cal_p90 = np.maximum(cal_p90, cal_p50)
    nonconformity = np.maximum.reduce([cal_p10 - y_cal, y_cal - cal_p90, np.zeros_like(y_cal)])
    alpha = 0.10
    rank = min(
        len(nonconformity) - 1,
        int(np.ceil((len(nonconformity) + 1) * (1 - alpha))) - 1,
    )
    correction = float(np.partition(nonconformity, rank)[rank])

    # Final metrics are reported on a third, untouched test partition.
    test_p10 = models[0.10].predict(X_test)
    test_p50 = models[0.50].predict(X_test)
    test_p90 = models[0.90].predict(X_test)
    test_p10 = np.minimum(test_p10, test_p50)
    test_p90 = np.maximum(test_p90, test_p50)
    corrected_test_p10 = test_p10 - correction
    corrected_test_p90 = test_p90 + correction
    corrected_cal_p10 = cal_p10 - correction
    corrected_cal_p90 = cal_p90 + correction
    rows_accounted = int(len(y_train) + len(y_cal) + len(y_test))
    metrics = {
        "fit_rows": int(len(y_train)),
        "calibration_rows": int(len(y_cal)),
        "test_rows": int(len(y_test)),
        "all_valid_labelled_rows_accounted": rows_accounted == int(len(cleaned)),
        "p50_mae_min": float(mean_absolute_error(y_test, test_p50)),
        "p50_rmse_min": float(np.sqrt(mean_squared_error(y_test, test_p50))),
        "p50_r2": float(r2_score(y_test, test_p50)) if len(np.unique(y_test)) > 1 else None,
        "raw_p10_p90_coverage": float(np.mean((y_test >= test_p10) & (y_test <= test_p90))),
        "calibration_corrected_interval_coverage": float(
            np.mean((y_cal >= corrected_cal_p10) & (y_cal <= corrected_cal_p90))
        ),
        "corrected_interval_coverage": float(
            np.mean((y_test >= corrected_test_p10) & (y_test <= corrected_test_p90))
        ),
        "corrected_interval_mean_width_min": float(
            np.mean(corrected_test_p90 - corrected_test_p10)
        ),
        "conformal_correction_min": correction,
        "nominal_interval_coverage": 0.90,
        "validation_scope": (
            "untouched test holdout; exact duplicate rows "
            "grouped before fit/calibration/test split; "
            "conformal correction estimated on a separate calibration partition"
        ),
    }

    (out / "models").mkdir(parents=True, exist_ok=True)
    bundle_path = out / "models" / "railai_delay_v6_2.joblib"
    bundle = {
        "version": VERSION,
        "trained_at_utc": utc_now(),
        "target": "Historical Delay (min)",
        "feature_order": [
            "distance_km",
            "weather",
            "day_of_week",
            "time_of_day",
            "train_type",
            "route_congestion",
        ],
        "categories": categories,
        "distance_median": distance_median,
        "models": models,
        "conformal_correction_min": correction,
        "metrics": metrics,
        "dataset_sha256": manifest["archive_sha256"],
        "training_rows": int(len(y_train)),
        "calibration_rows": int(len(y_cal)),
        "test_rows": int(len(y_test)),
        "synthetic": False,
    }
    joblib.dump(bundle, bundle_path, compress=3)
    manifest["row_accounting"] = accounting
    manifest["training_status"] = "training_completed"
    manifest["training"] = {
        "version": VERSION,
        "completed_at_utc": utc_now(),
        "model_path": str(bundle_path),
        "dataset_sha256": manifest["archive_sha256"],
        "rows_fit": int(len(y_train)),
        "rows_calibration": int(len(y_cal)),
        "rows_test": int(len(y_test)),
        "rows_accounted_for": rows_accounted,
        "rows_missing_target_excluded": accounting["missing_or_non_numeric_target_rows_excluded"],
        "duplicates_dropped": 0,
        "metrics": metrics,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (out / "reports" / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    return {"manifest": manifest, "metrics": metrics, "model_path": str(bundle_path)}


def predict_real_delay(
    row: dict[str, Any], model_path: str | Path = "models/railai_delay_v6_2.joblib"
) -> dict[str, Any]:
    bundle = joblib.load(model_path)
    frame = pd.DataFrame(
        [
            {
                "distance_km": row.get("distance_km"),
                "weather": row.get("weather", "Unknown"),
                "day_of_week": row.get("day_of_week", "Unknown"),
                "time_of_day": row.get("time_of_day", "Unknown"),
                "train_type": row.get("train_type", "Unknown"),
                "route_congestion": row.get("congestion", "Unknown"),
            }
        ]
    )
    X = _encode(frame, bundle["categories"], bundle["distance_median"])
    models = bundle["models"]
    p10 = float(models[0.10].predict(X)[0]) - bundle["conformal_correction_min"]
    p50 = float(models[0.50].predict(X)[0])
    p90 = float(models[0.90].predict(X)[0]) + bundle["conformal_correction_min"]
    p10, p90 = min(p10, p50), max(p90, p50)
    return {
        "prediction": {
            "delay_p10_min": round(p10, 1),
            "delay_p50_min": round(p50, 1),
            "delay_p90_min": round(p90, 1),
            "interval_width_min": round(p90 - p10, 1),
        },
        "model": {
            "name": "User-dataset quantile HistGradientBoosting + conformal interval",
            "version": bundle["version"],
            "dataset_sha256": bundle["dataset_sha256"],
            "training_rows": bundle["training_rows"],
            "calibration_rows": bundle["calibration_rows"],
            "synthetic_only": False,
            "target": bundle["target"],
        },
        "notice": (
            "Historical-pattern delay estimate trained on the user's "
            "labelled dataset. Not live train tracking."
        ),
    }


def model_status(model_path: str | Path = "models/railai_delay_v6_2.joblib") -> dict[str, Any]:
    path = Path(model_path)
    if not path.is_file():
        return {
            "status": "real_dataset_model_not_installed",
            "active_model": "synthetic_demo_baseline",
            "synthetic_only": True,
            "message": "A verified user-dataset model has not yet been trained and installed.",
        }
    try:
        bundle = joblib.load(path)
        return {
            "status": "ready",
            "active_model": "user_dataset",
            "synthetic_only": False,
            "version": bundle.get("version"),
            "dataset_sha256": bundle.get("dataset_sha256"),
            "training_rows": bundle.get("training_rows"),
            "calibration_rows": bundle.get("calibration_rows"),
            "test_rows": bundle.get("test_rows"),
            "metrics": bundle.get("metrics"),
        }
    except Exception as exc:
        return {
            "status": "model_load_error",
            "active_model": "synthetic_demo_baseline",
            "synthetic_only": True,
            "error": type(exc).__name__,
        }


def main() -> None:
    parser = argparse.ArgumentParser(prog="sentinelx-data")
    sub = parser.add_subparsers(dest="command", required=True)
    inspect_parser = sub.add_parser("inspect")
    inspect_parser.add_argument("archive")
    train_parser = sub.add_parser("train")
    train_parser.add_argument("archive")
    train_parser.add_argument("--output-dir", default=".")
    train_parser.add_argument("--calibration-fraction", type=float, default=0.20)
    args = parser.parse_args()
    if args.command == "inspect":
        manifest, _ = inspect_archive(args.archive)
        print(json.dumps(manifest, indent=2))
    else:
        result = train_archive(args.archive, args.output_dir, args.calibration_fraction)
        print(
            json.dumps(
                {
                    "metrics": result["metrics"],
                    "model_path": result["model_path"],
                    "row_accounting": result["manifest"]["row_accounting"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
