# Documentation index

[Passenger release](../CHANGELOG.md) · [Installation](../mobile/android/README.md) · [API guide](API_REFERENCE.md) · [Speed and halts](GPS_TRACKING.md) · [Data audit and training](DATASETS.md) · [History](HISTORICAL_ANALYSIS.md) · [Privacy](PRIVACY.md) · [Journal](CONTRIBUTIONS.md) · [Troubleshooting](TROUBLESHOOTING.md)

[Live tracker and learning setup](TRACKER.md) · [Five-minute project review](REVIEWER_GUIDE.md) · [Release downloads](https://github.com/syedayaan110/RailAI-Sentinel-X/releases)

This is the ordered reading path for RailAI Sentinel X. Start at the top if you are new to the repository; use the later sections as implementation references.

## A. Get running

**[Beginner walkthrough](BEGINNER_GUIDE.md)** — plain-English explanations, demo tour, setup, sample API request and troubleshooting.

1. [Quickstart](QUICKSTART.md) — prerequisites, installation, local server and tests.
2. [Feature guide](FEATURES.md) — passenger features, device support and separate lab experiments.

## B. Understand the system

3. [Architecture](ARCHITECTURE.md) — browser UI, FastAPI routes and Python modules.
4. [Model card](MODEL_CARD.md) — model types, intended use and known limits.
5. [Benchmark methodology](BENCHMARKS.md) — next-stop forecasts, platform and halt results, and separate synthetic tests.

## C. Understand data and risk

6. [Data pipeline](DATA_PIPELINE.md) — archive inventory, CRC checks, supported schema, row accounting and fit/calibration/test split.
7. [Data policy](../data/README.md) — what data is and is not included.
8. [Safety and validation](SAFETY_AND_VALIDATION.md) — prohibited uses and required future assurance.

## D. Operate and evolve

9. [Roadmap](ROADMAP.md) — outstanding engineering and validation work.
10. [Release provenance](RELEASE_PROVENANCE.md) — the 7.0 passenger tracker and the earlier lab releases.
11. [Deployment register](DEPLOYMENTS.md) — current and archived Vercel snapshots.

## Repository entry points

| Location | Responsibility |
|---|---|
| ../app.py | FastAPI app, request schemas and API routes |
| ../public/index.html | Passenger tracker. See public/lab.html for lab controls |
| ../src/sentinelx/ | Model, data, fusion, drift, corridor and archive modules |
| ../tests/ | Automated tests for API, core modules, archive bundling and real-data pipeline |
| ../.github/workflows/ci.yml | Continuous integration test matrix |
| ../.github/workflows/train-model.yml | Manually triggered private Kaggle training |
| ../pyproject.toml | Python package metadata and development dependencies |
| ../vercel.json | Vercel platform configuration |

Source paths are intentionally kept stable. This index organizes how the repository is read; it does not change runtime import paths.
