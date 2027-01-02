# Quickstart

For immediate passenger use open the [website](https://railai-sentinel-x.vercel.app), enter a train number and check the origin date. Use [Android installation](../mobile/android/README.md) for the native preview or your browser menu to install the web app. The local setup below provides the sample, archive and inference without credentials.

To try the dashboard without a live request, choose **My stop** → **Lalitpur Jn** on the opening sample and press **Play demo**. Choose **Stop history** to compare previous runs at that station.

Check `/api/v7/model` for the passenger model and `/api/model/status` for the lab. The `synthetic-demo` label in `/api/health` refers to the lab. To check the passenger archive, [read a station history](API_REFERENCE.md#read-a-station-history).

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

- Train tracker at http://127.0.0.1:8000 with a [RailRadar setup guide](TRACKER.md)
- Research lab at http://127.0.0.1:8000/lab
- API schema: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/api/health
- Passenger model at http://127.0.0.1:8000/api/v7/model
- Research lab model at http://127.0.0.1:8000/api/model/status

The UI and API are served by the FastAPI application. Camera AI libraries and model weights are loaded in the browser on demand when detection is started.

## 4. Run checks

~~~bash
python -m compileall -q app.py src tests
python -m pytest
~~~

CI uses Python 3.12 and 3.14. Run both locally when those interpreters are available.

## 5. Rebuild the passenger model

The app includes a trained model and history summaries. To recreate them, follow the [public archive workflow](DATASETS.md#rebuild-on-linux-with-python-312). The next two sections cover optional research lab training.

### Inspect private archives

Do not put private source archives in the public repository. Keep the original archive unchanged and store it in a private location.

For an archive available on your machine:

~~~bash
python -m sentinelx.realdata inspect "path/to/railway-data.zip"
~~~

Only supported, documented labelled CSV/TSV columns can enter supervised training. The audit records unsupported formats and schema mismatches rather than guessing labels.

## 6. Train an optional lab model

~~~bash
python -m sentinelx.realdata train "path/to/railway-data.zip" --output-dir .
~~~

The trainer creates an audit manifest, training metrics report and model bundle. Read [Data pipeline](DATA_PIPELINE.md) before publishing any artifact. The default public deployment does not contain the user's private source archive.

## 7. Camera AI

Open the Camera AI tab and press Start camera + AI. The browser asks for camera permission, then downloads TensorFlow.js and COCO-SSD MobileNet V2 weights from the configured CDN. Detection runs locally in the browser tab. A network connection is required for the first model load.

The COCO model detects common object classes. It is not a railway track hazard detector and is not a safety-rated warning system.

## Optional browser regression test

With the local server on port 8000, run the following in a second activated terminal. The test simulates permission denial, a 20 m/s reading, a stop, history selection and an offline reload. It makes no live provider request.

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/check_passenger.py
```

Set CHROMIUM_PATH to the executable path if using a system Chromium installation. For native Android, follow the separate [build instructions](../mobile/android/README.md).
