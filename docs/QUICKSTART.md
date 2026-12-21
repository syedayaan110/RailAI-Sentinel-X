# Quickstart

> **Hosted deployment status:** The [production UI](https://railai-sentinel-x.vercel.app) and [latest deployment snapshot](https://railai-sentinel-qgdpuz7yq-ayaan-hasan.vercel.app) returned HTTP 200 on 21 December 2026. The production `/api/health` endpoint returned HTTP 404. API-dependent features are not verified on this release; use the local FastAPI setup for backend experiments. See [deployment history](DEPLOYMENTS.md).

## 1. Requirements

- Python 3.12 or a version inside the range declared in pyproject.toml.
- Git, if cloning the repository.
- A modern browser for the UI.
- Camera and geolocation permissions are optional and only requested after you start the corresponding feature.

## 2. Install

From the repository root:

~~~bash
python -m pip install -e ".[dev]"
~~~

The editable install loads the Python package from src/sentinelx and installs the test tools.

## 3. Start the application

~~~bash
uvicorn app:app --reload --port 8000
~~~

Open:

- UI: http://127.0.0.1:8000
- API schema: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/api/health
- Model status: http://127.0.0.1:8000/api/model/status

The UI and API are served by the FastAPI application. Camera AI libraries and model weights are loaded in the browser on demand when detection is started.

## 4. Run checks

~~~bash
python -m compileall -q app.py src tests
python -m pytest
~~~

CI uses Python 3.12 and 3.14. Run both locally when those interpreters are available.

## 5. Inspect real-data archives

Do not put private source archives in the public repository. Keep the original archive unchanged and store it in a private location.

For an archive available on your machine:

~~~bash
python -m sentinelx.realdata inspect "path/to/railway-data.zip"
~~~

Only supported, documented labelled CSV/TSV columns can enter supervised training. The audit records unsupported formats and schema mismatches rather than guessing labels.

## 6. Train a model

~~~bash
python -m sentinelx.realdata train "path/to/railway-data.zip" --output-dir .
~~~

The trainer creates an audit manifest, training metrics report and model bundle. Read [Data pipeline](DATA_PIPELINE.md) before publishing any artifact. The default public deployment does not contain the user's private source archive.

## 7. Camera AI

Open the Camera AI tab and press Start camera + AI. The browser asks for camera permission, then downloads TensorFlow.js and COCO-SSD MobileNet V2 weights from the configured CDN. Detection runs locally in the browser tab. A network connection is required for the first model load.

The COCO model detects common object classes. It is not a railway track hazard detector and is not a safety-rated warning system.
