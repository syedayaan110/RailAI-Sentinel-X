<p align="center"><img src="assets/portfolio-banner.svg" width="100%" alt="RailAI Sentinel X railway delay research"></p>

# RailAI Sentinel X

Track a train by number and origin date, explore its route, and compare expected and reported arrivals. The [tracker setup](docs/TRACKER.md) explains how to connect RailRadar and enable persistent learning. The original research lab is available at `/lab`.

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

[Demo](https://railai-sentinel-x.vercel.app) · [Quickstart](docs/QUICKSTART.md) · [Benchmarks](docs/BENCHMARKS.md) · [Model card](docs/MODEL_CARD.md)

> [!CAUTION]
> The initial journey is a labelled sample. Live reports come from an independent provider. Not validated for railway operations, train control or safety-critical decisions. No verified real-data model is included.

[Documentation index](docs/INDEX.md) · [Evaluation](#reproducible-evaluation) · [Installation](#run-locally) · [Contributing](CONTRIBUTING.md)

## Start here if you're new

**[Read the beginner guide](docs/BEGINNER_GUIDE.md)** — understand the problem, try the browser demo, install from scratch, submit a sample API request, interpret model results and explore the code.

1. Open the browser demo or run the local setup.
2. Enter a train number with RailRadar configured, or choose Research Lab for a fictional journey.
3. Check model status and understand the prediction interval.
4. Read the benchmark and source walkthrough before extending the project.

## Scope

- On-demand RailRadar tracking, interactive map and online arrival correction.

- Delay estimation with P10/P50/P90-style outputs and input validation.
- Synthetic corridor scheduling, drift and example sensor-fusion experiments.
- Browser-local generic object detection; not a validated rail-defect detector.
- A separate audited training pipeline for authorized labelled data.

## Reproducible evaluation of the research lab

Five runs on simulated data, with 780 held-out observations per run. Results do not establish real-world railway performance.

| Predictor | Mean absolute error |
| --- | ---: |
| Training median | 9.60 min |
| Linear regression | 4.29 min |
| Boosted median | 4.44 min |

Held-out interval coverage improved from 72.1% to 80.5% after calibration. Linear regression outperformed the boosted median on every synthetic split. The generator contains many linear terms. [Methodology and results](docs/BENCHMARKS.md).

## Run locally

Python 3.12–3.14. From a fresh virtual environment:

```bash
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
cd RailAI-Sentinel-X
python -m pip install -e ".[dev]"
uvicorn app:app --reload --port 8000
```

Open `http://127.0.0.1:8000` or `http://127.0.0.1:8000/docs` for the API schema.

Run the checks:

```bash
python -m compileall -q app.py src tests
python -m pytest
```

[CI run](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/49050539309): Python 3.12 and 3.14 jobs succeeded.

## Structure and documentation

| Path | Purpose |
| --- | --- |
| [src/sentinelx/](src/sentinelx/) | ML, data, sensor fusion and service modules |
| [public/](public/) | Browser UI |
| [tests/](tests/) | API, model, archive and real-data pipeline tests |
| [scripts/](scripts/) | Synthetic benchmark reproduction |
| [docs/INDEX.md](docs/INDEX.md) | Full documentation index |

Read [architecture](docs/ARCHITECTURE.md), [features](docs/FEATURES.md), [data pipeline](docs/DATA_PIPELINE.md), [safety](docs/SAFETY_AND_VALIDATION.md) and [deployment history](docs/DEPLOYMENTS.md) before extending the prototype.

<img src="assets/saiyan-divider.svg" width="100%" alt="Seven Dragon Balls section divider">

## Attribution and limitations

Internal Smart India Hackathon 2026 team project. Ayaan Hasan coordinated team responsibilities and communication. Subsequent changes used AI coding assistance. See [release provenance](docs/RELEASE_PROVENANCE.md). Real-world evaluation is pending. Existing proprietary demo terms remain unchanged; this README does not grant a new license.

[Previous full README and release history](README-previous.md)
