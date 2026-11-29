# RailAI Sentinel X v6.1

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

**Modular railway ETA and advisory decision-support research prototype.** This release combines a synthetic quantile delay model, interval calibration, range-based OOD warnings, sensor fusion, transparent heuristic risk factors, a toy corridor simulator and a sequential drift experiment.

> [!CAUTION]
> **Research/demo only.** Not certified, approved or validated for railway operations. Never use this software to control trains, signalling, interlocking, brakes or movement authority. The demo has no live rail feed or actuator/control interface. Read [Safety and Validation](docs/SAFETY_AND_VALIDATION.md).

## Release provenance

V6.1 is a rebuilt modular implementation based on the available project specification and recovered design notes. The previously supplied incremental V6 Git bundle did not contain all required Git objects, so this is not represented as a byte-for-byte recovery of that bundle. The old V5 Git state is preserved in the `v5-archive` branch.

## Public demo

A responsive browser UI is served by the FastAPI app. It includes an ETA lab, sensor-fusion lab, single-track corridor experiment, drift monitor and synthetic benchmark view. API documentation is at `/docs` and health is at `/api/health`.

## What's included

| Module | Capability |
|---|---|
| Delay model | P10/P50/P90 quantile gradient boosting with a held-out conformal interval correction |
| OOD guard | Transparent category/range warnings |
| Sensor fusion | Age, range and disagreement checks before confidence-weighted combination |
| Risk layer | Human-readable heuristic review factors, never an accident probability |
| Corridor lab | FCFS, priority, Smith and bounded look-ahead policy comparisons |
| Drift lab | Seeded Page-Hinkley-like mean-shift experiment |
| API/UI | FastAPI endpoints and responsive browser UI |
| Tests | API validation, model, fusion, corridor, drift and safety-boundary tests |

## Python versions

- **Local development default:** Python 3.14 (`.python-version`).
- **CI matrix:** Python 3.12 and 3.14.
- **Vercel runtime:** Python 3.14. Vercel currently documents Python 3.12–3.14 support.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest
python -m uvicorn app:app --reload
```

Open `http://127.0.0.1:8000` for the UI and `http://127.0.0.1:8000/docs` for the API explorer.

## CLI

```bash
sentinelx doctor
sentinelx benchmark
sentinelx simulate --seed 17
sentinelx drift --seed 9
```

## API

- `GET /api/health`
- `POST /api/predict`
- `POST /api/fusion`
- `GET /api/corridor/sample`
- `POST /api/corridor`
- `POST /api/drift`
- `GET /api/benchmarks`

## Data and evidence

The app generates a reproducible synthetic dataset in memory. No live train feed or real railway records are bundled. Benchmark metrics are recalculated on a held-out synthetic sample and must not be presented as real railway accuracy. See [docs/BENCHMARKS.md](docs/BENCHMARKS.md), [docs/MODEL_CARD.md](docs/MODEL_CARD.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Deployment

The FastAPI entrypoint is `app.py`; Vercel detects FastAPI projects with an `app` instance and supports Python 3.14. The `public/` folder contains the browser interface. Deploy the `main` branch to the Vercel project configured for this application. The previous V5 GitHub state is preserved on the `v5-archive` branch.
