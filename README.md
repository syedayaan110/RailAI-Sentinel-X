# RailAI Sentinel X v6.2

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

**Indian Railways delay-intelligence research platform.** V6.2 adds an auditable user-data ZIP training pipeline, quantile delay estimates with a calibration interval, a refreshed Indian Railways-inspired website and optional browser-side GPS/camera/depth capability checks.

> [!CAUTION]
> Research/demo only. Not certified, approved or validated for railway operations. Never use this software to control trains, signalling, interlocking, brakes or movement authority. Browser GPS/camera/LiDAR are optional device observations, not certified trackside sensors or live railway feeds.

## Public demo

[Open the RailAI Sentinel X public demo](https://railai-sentinel-x.vercel.app) · [Open this exact V6.2 deployment](https://railai-sentinel-x-8gk0h2aur-ayaan-hasan.vercel.app)

The new production deployment is published inside the existing Vercel project (no new Vercel project or GitHub repository). The permanent `railai-sentinel-x.vercel.app` domain now points to the new deployment; the second link above is its immutable version-specific URL.

## V6.2 additions

- **User dataset pipeline:** inventories every ZIP member, validates ZIP CRCs, reads CSV/TSV files in bounded chunks, detects the documented labelled delay schema, hashes the archive and emits a per-member manifest.
- **Row accounting:** duplicate observations are preserved; rows without numeric delay labels are counted and explicitly excluded from supervised fitting; valid labelled rows are allocated to fitting or interval calibration.
- **Quantile regression:** P10/P50/P90 HistGradientBoosting models with an empirical conformal interval correction on held-out calibration rows.
- **Real-model integration:** when `models/railai_delay_v6_2.joblib` exists, the API uses it; otherwise it explicitly identifies the synthetic demonstration fallback.
- **Indian Railways design:** modern dark-navy / saffron / gold theme, Vande Bharat and Vande Bharat Sleeper imagery, luxury-rail gallery cards, scroll reveal, image zoom and responsive layout.
- **Sensor hub:** browser Geolocation, camera preview and WebXR depth-sensing capability check. They do not automatically upload data or contribute to model training.

## The first supported supervised schema

The real-data trainer starts with the seven-column labelled schema documented in the project's earlier dataset pipeline:

| Canonical field | Examples of accepted source headers |
|---|---|
| Distance (km) | `Distance Between Stations (km)`, `distance_km` |
| Weather | `Weather Conditions`, `weather` |
| Day | `Day of the Week`, `day_of_week` |
| Time | `Time of Day`, `time_of_day` |
| Train type | `Train Type`, `train_type` |
| Target delay (min) | `Historical Delay (min)`, `delay_minutes` |
| Route congestion | `Route Congestion`, `congestion` |

If the uploaded ZIP has a different schema, the pipeline records its columns and fails closed rather than training against a guessed target. Timetables and reference tables are not treated as delay labels.

## Run data audit and training locally

```bash
python -m pip install -e ".[dev]"
python -m sentinelx.realdata inspect "ir_train data.zip"
python -m sentinelx.realdata train "ir_train data.zip" --output-dir .
python -m pytest
```

Data partitioning: valid labelled rows are accounted for across a 65% fit partition, 20% calibration partition and 15% untouched test partition by default. Exact duplicates stay within one partition. The conformal interval correction is estimated on calibration rows; headline MAE/RMSE/R² and corrected interval coverage are measured on the separate untouched test rows. All valid labelled observations are accounted for, but test observations are deliberately not fitted to the estimator.

Outputs:
- `reports/dataset_manifest.json`: file/member inventory, compressed/uncompressed sizes, CRC validation, source columns, parsed row counts, missing labels, archive SHA-256 and row accounting.
- `reports/training_metrics.json`: P50 MAE/RMSE/R² and raw/corrected interval coverage on the calibration sample.
- `models/railai_delay_v6_2.joblib`: quantile model bundle with data hash, feature order, category maps and calibration correction.

Raw user data is **not** committed to this public repository. Keep the original archive unchanged and store it privately.

## Private Kaggle training workflow

The manual GitHub Actions workflow [Train railway model from private Kaggle dataset](.github/workflows/train-model.yml) downloads a private Kaggle dataset. Upload the user's original ZIP to a private Kaggle dataset; keep it private. Configure the repository secret `KAGGLE_API_TOKEN` (or both legacy secrets `KAGGLE_USERNAME` and `KAGGLE_KEY`), then run the workflow with the Kaggle slug `owner/name`. The workflow safely expands nested ZIP archives, preserves source members under separate paths, builds a combined input archive, and runs CRC/schema/row accounting before training. By default, raw data, the trained model and detailed reports remain on the ephemeral runner; only a short metrics summary is written to the Actions run. Publishing the model is an explicit opt-in and should be used only after checking the dataset's license and privacy implications.

## API

- `GET /api/health`
- `GET /api/model/status`
- `POST /api/predict`
- `POST /api/fusion`
- `GET /api/corridor/sample`
- `POST /api/corridor`
- `POST /api/drift`
- `GET /api/benchmarks`

## Important limits

- A model trained on historical patterns is not automatically a live ETA model. Prediction quality depends on a valid target definition and only using features known at prediction time.
- A timetable gives scheduled service information; it is not an observed delay label.
- GPS/camera/depth availability varies by device, browser and permissions. The current UI exposes capability checks/previews only; no sensor stream is automatically sent to the backend.
- Generic browser LiDAR access is not universal. Supported WebXR depth sensing requires compatible hardware/browser; other devices need their vendor SDK or a secure sensor bridge.
- The corridor simulator is a toy experiment, not operational dispatch optimisation.
