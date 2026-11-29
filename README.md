# RailAI Sentinel X v6.2

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

**Indian Railways delay-intelligence research platform.** V6.2 adds an auditable user-data ZIP training pipeline, quantile delay estimates with a calibration interval, a refreshed Indian Railways-inspired website and optional browser-side GPS/camera/depth capability checks.

> [!CAUTION]
> Research/demo only. Not certified, approved or validated for railway operations. Never use this software to control trains, signalling, interlocking, brakes or movement authority. Browser GPS/camera/LiDAR are optional device observations, not certified trackside sensors or live railway feeds.

## Public demo

[Open the existing RailAI Sentinel X public demo](https://railai-sentinel-x.vercel.app)

The existing production project and domain are retained. The Vercel deployment is immutable; publishing a changed version to that same project/domain requires a new production deployment. No replacement project or repository is created.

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

Outputs:
- `reports/dataset_manifest.json`: file/member inventory, compressed/uncompressed sizes, CRC validation, source columns, parsed row counts, missing labels, archive SHA-256 and row accounting.
- `reports/training_metrics.json`: P50 MAE/RMSE/R² and raw/corrected interval coverage on the calibration sample.
- `models/railai_delay_v6_2.joblib`: quantile model bundle with data hash, feature order, category maps and calibration correction.

Raw user data is **not** committed to this public repository. Keep the original archive unchanged and store it privately.

## Private Kaggle training workflow

The manual GitHub Actions workflow `Train railway model from private Kaggle dataset` can download a private Kaggle dataset. Configure the repository secret `KAGGLE_API_TOKEN` (recommended by the current Kaggle CLI), or both legacy secrets `KAGGLE_USERNAME` and `KAGGLE_KEY`. Then provide the private dataset slug `owner/name` when running the workflow. By default it writes a short summary to the workflow run and does not publish the model or data-derived files. Committing the trained model and manifest to this public repository is an explicit opt-in; use it only after checking dataset rights, privacy and model-release implications.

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
