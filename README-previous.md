# RailAI Sentinel X

> **Archive** · This page describes the earlier synthetic lab. See [RailAI 7.0](README.md) for the passenger tracker and [current model results](docs/BENCHMARKS.md).

## Project at a glance

| Area | Evidence |
| --- | --- |
| Purpose | Explore delay estimates and uncertainty with a synthetic railway research lab |
| Stack | Python, FastAPI, scikit-learn, HTML/JavaScript, TensorFlow.js |
| Review | [Architecture](docs/ARCHITECTURE.md) · [Model card](docs/MODEL_CARD.md) · [Tests](tests/) · [CI history](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml) |
| Validation | Synthetic demo only; no verified operational performance or deployed real-data model |

**Project role** · Ayaan Hasan led the team during the Smart India Hackathon 2026 internal round, coordinating responsibilities and communication. The prototype was a team effort. Subsequent development, including the comparison and tests below, used AI coding assistance. [Release history](docs/RELEASE_PROVENANCE.md)

<p align="center">
  <img src="assets/ultra-instinct-banner.svg" alt="Ultra Instinct inspired RailAI Sentinel X banner" width="100%">
</p>

<p align="center">
  <a href="https://railai-sentinel-x.vercel.app">Open the current demo</a>
  ·
  <a href="docs/QUICKSTART.md">Run locally</a> · <a href="docs/MODEL_CARD.md">Read the model card</a>
</p>

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

Explore how a delay estimate changes when you change a journey input. The V6.3 browser interface uses the V6.2 Python API. The public repository includes a seeded synthetic model and a separate pipeline for training on authorised data.

> [!CAUTION]
> Research/demo only. This project is not certified, approved or validated for railway operations. Never use it to control trains, signals, interlocking, brakes, points or movement authority. It has no live railway feed or operational control interface.

[Reproduction guide](docs/REVIEWER_GUIDE.md) · [36 tests passed on both Python 3.12 and 3.14](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/49049916899) · [Deployment history](docs/DEPLOYMENTS.md)

## How well does the model predict delays?

Linear regression gave the lowest mean absolute error in all five synthetic runs. The quantile models also estimate a range. Calibration raised the share of held-out targets inside that range from **72.1% to 80.5%**, close to the 80% target.

| Estimate | Mean absolute error | Root mean squared error |
|---|---:|---:|
| Training median | 9.60 min | 12.00 min |
| Linear regression | **4.29 min** | **5.39 min** |
| Boosted median | 4.44 min | 5.57 min |

Each run held out 780 simulated journeys. [Reproduce the comparison](docs/BENCHMARKS.md#reproduce-the-comparison) · [All five runs](docs/results/synthetic.json) · [Regression tests](tests/test_demo_evaluation.py)

## A first experiment

1. Open the [ETA lab](https://railai-sentinel-x.vercel.app) and check [model status](https://railai-sentinel-x.vercel.app/api/model/status).
2. Keep the defaults and select **Estimate delay**. Record the lower, median and upper estimates.
3. Change one input and run it again. Compare the change in the median with the change in the interval width.

The [model card](docs/MODEL_CARD.md) explains the three quantile estimates. A synthetic benchmark can exercise the pipeline. Measuring real-world error requires independent labelled journeys.

## Run locally

Use Python 3.12, 3.13 or 3.14 in a virtual environment. The [package configuration](pyproject.toml) currently excludes Python 3.15.

~~~bash
python -m pip install -e ".[dev]"
uvicorn app:app --reload --port 8000
~~~

Open http://127.0.0.1:8000 for the UI and http://127.0.0.1:8000/docs for the API schema.

Run the test suite from the repository root.

~~~bash
python -m compileall -q app.py src tests
python -m pytest
~~~

## Features and limitations

- **ETA lab** — delay-estimation API with P10/P50/P90-style outputs, input validation and model-status disclosure.
- **Sensor fusion** — confidence-, age- and disagreement-aware fusion of example sensor readings.
- **Camera AI** — browser-local TensorFlow.js and COCO-SSD MobileNet V2 detection, bounding boxes, confidence threshold, class filters, FPS and annotated snapshot saving.
- **Device hub** — optional browser geolocation and WebXR depth-sensing compatibility check.
- **Corridor lab** — synthetic single-track policy comparison.
- **Drift monitor** — seeded synthetic concept-drift experiment.
- **Benchmarks** — model status, data provenance and available benchmark metrics.

Camera AI detects common COCO object classes. It is **not** trained or validated to detect broken rails, signals, track defects, stones or all track obstructions. Browser camera frames and GPS readings are not uploaded by the current UI.

See [Feature guide](docs/FEATURES.md) for the full scope and limitations.

## Training and evaluation

The manual [private Kaggle training workflow](.github/workflows/train-model.yml) downloads a private dataset, safely expands nested ZIPs, audits supported CSV/TSV members, checks the documented labelled schema and trains only valid labelled delay rows.

The current trainer separates fit, calibration and untouched test groups, keeps exact duplicate rows in a single partition, and reports final predictive metrics on the untouched test partition. Raw datasets and detailed data-derived artifacts are not published by default. See [Data pipeline](docs/DATA_PIPELINE.md).

**Training status:** this repository does not include the original private archive or a dataset-trained model artifact. Unless an authorized training run produces and installs one, the deployed API uses its explicitly identified synthetic-demo fallback. No real-data training result is claimed here.

## Reference

<details>
<summary>Documentation by topic</summary>

Start with [the documentation index](docs/INDEX.md). It orders the project material from setup to implementation, data, validation and deployment.

1. [Quickstart](docs/QUICKSTART.md) — install, run locally and execute tests.
2. [Feature guide](docs/FEATURES.md) — what each tab and sensor integration actually does.
3. [Architecture](docs/ARCHITECTURE.md) — browser, FastAPI and Python package boundaries.
4. [Data pipeline](docs/DATA_PIPELINE.md) — ZIP audit, schema, split design and privacy.
5. [Model card](docs/MODEL_CARD.md) — intended use, model variants and limitations.
6. [Benchmark methodology](docs/BENCHMARKS.md) — synthetic versus user-data evaluation.
7. [Safety and validation](docs/SAFETY_AND_VALIDATION.md) — hard operating limits.
8. [Roadmap](docs/ROADMAP.md) — engineering work still required.
9. [Release provenance](docs/RELEASE_PROVENANCE.md) — how the code line evolved.
10. [Deployment register](docs/DEPLOYMENTS.md) — current and archived production snapshots.

</details>

<details>
<summary>API routes</summary>

| Method | Route | Purpose |
|---|---|---|
| GET | /api/health | Runtime health and active environment |
| GET | /api/model/status | Synthetic fallback or installed user-data model |
| POST | /api/predict | Journey delay estimate |
| POST | /api/fusion | Fuse sensor readings |
| GET | /api/corridor/sample | Generate and compare a corridor scenario |
| POST | /api/corridor | Evaluate supplied synthetic train slots |
| POST | /api/drift | Run a seeded drift experiment |
| GET | /api/benchmarks | Return benchmark summary |

</details>

<details>
<summary>Repository map</summary>

~~~text
RailAI-Sentinel-X/
├── .github/
│   └── workflows/
│       ├── ci.yml                 # Python test matrix
│       └── train-model.yml        # Manual private Kaggle training
├── data/
│   └── README.md                  # Data and privacy policy
├── docs/
│   ├── INDEX.md                   # Ordered documentation entry point
│   ├── QUICKSTART.md              # Local setup and test commands
│   ├── FEATURES.md                # UI and sensor feature guide
│   ├── ARCHITECTURE.md            # System architecture
│   ├── DATA_PIPELINE.md           # Archive audit and training
│   ├── MODEL_CARD.md              # Intended use and model limits
│   ├── BENCHMARKS.md              # Evaluation methodology
│   ├── SAFETY_AND_VALIDATION.md   # Safety boundary
│   ├── ROADMAP.md                 # Next engineering steps
│   ├── RELEASE_PROVENANCE.md      # Version history and provenance
│   └── DEPLOYMENTS.md             # Vercel release links
├── legacy/
│   └── README.md                  # Archived V5 context
├── public/
│   └── index.html                 # Compact V6.3 browser UI
├── src/
│   └── sentinelx/
│       ├── archive_bundle.py      # Safe nested ZIP bundling
│       ├── cli.py                 # Command-line entry point
│       ├── config.py              # Shared configuration
│       ├── corridor.py            # Scheduling experiments
│       ├── data.py                # Synthetic/demo data
│       ├── delay_model.py         # Synthetic quantile model
│       ├── drift.py               # Drift experiments
│       ├── fusion.py              # Sensor fusion
│       ├── ood.py                 # Input range checks
│       ├── realdata.py            # ZIP audit and user-data training
│       ├── risk.py                # Heuristic review indicator
│       └── service.py             # Model loading and prediction service
├── tests/                         # API, core, archive and real-data tests
├── app.py                         # FastAPI application and routes
├── pyproject.toml                 # Package metadata and dev dependencies
├── requirements.txt               # Vercel/runtime dependencies
├── requirements-dev.txt           # Development dependencies
└── vercel.json                    # Vercel configuration
~~~

Keep the existing source paths stable. The frontend is served from public/index.html; the Python package lives under src/sentinelx; tests mirror the API and core modules.

</details>

<details>
<summary>Compare Vercel deployments</summary>

| Order | Release | What it represents | Deployment |
|---|---|---|---|
| **Current** | **V6.3 update** | Valid default visibility, regression baselines and held-out interval coverage | [Open current lab](https://railai-sentinel-x.vercel.app) |
| Archived | V6.3 | Original compact tabbed UI and browser detection | [Original V6.3](https://railai-sentinel-7idfwj0e4-ayaan-hasan.vercel.app) |
| Previous | V6.2 | Indian Railways visual refresh and hardened ZIP audit/training pipeline | [Open V6.2 deployment](https://railai-sentinel-8gk0h2aur-ayaan-hasan.vercel.app) |
| Earlier | V6.1 | Original compact modular ETA, fusion, corridor, drift and benchmark lab | [Open V6.1 deployment](https://railai-sentinel-frp0v8tda-ayaan-hasan.vercel.app) |

**Canonical address:** [https://railai-sentinel-x.vercel.app](https://railai-sentinel-x.vercel.app)

Deployment IDs, Vercel inspector links, release commits and status notes are maintained in [docs/DEPLOYMENTS.md](docs/DEPLOYMENTS.md).

</details>

## Maintenance

- CI runs compilation and pytest on Python 3.12 and 3.14.
- Private data training is a separate manually triggered workflow.
- Raw, private or licensed datasets must not be committed to this public repository.
- Update the documentation index and deployment register whenever project structure or production releases change.
