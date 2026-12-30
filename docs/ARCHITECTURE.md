# Architecture

## Passenger release

Browser assets in public/tracker and the Android WebView call the same FastAPI application. live.py validates the provider response, live_store.py protects the cache with a database transaction, arrival.py scores and corrects revisited forecasts, and passenger.py evaluates exported regression trees and decompresses archived summaries on demand. Training stays outside the web process. No uploaded pickle is loaded by the passenger API.

The first visit fetches a labelled sample. Only a submitted lookup or enabled refresh can use RailRadar. Live API responses are excluded from the service worker. Offline trip saving requires an explicit action. Browser-based ride detection runs locally. The native Android service has its own motion logic and can continue while its foreground notification is active. The optional journal stores local observations and syncs only when the server permits it and the passenger agrees.

The Vercel deployment saves tracking state in a private Blob snapshot. The server restores the snapshot into SQLite for each transaction and saves changes conditionally. Concurrent writes with a stale version fail. A dedicated PostgreSQL database takes precedence when configured. The passenger journal has a separate storage policy. See [API](API_REFERENCE.md), [database and training](DATASETS.md) and [journal controls](CONTRIBUTIONS.md).

## Research lab

The 7.0 application retains the [V6.3 research lab](https://railai-sentinel-x.vercel.app/lab) for separate experiments. The diagram below covers that lab. The passenger tracker uses the live and historical services described above.

~~~text
Research lab (public/lab.html)
  ├── ETA lab ─────────────> POST /api/predict ─────> model service / OOD guards
  ├── Sensor fusion ───────> POST /api/fusion ──────> confidence and age-aware fusion
  ├── Camera AI ───────────> TensorFlow.js + COCO-SSD in browser only
  ├── Device hub ──────────> browser Geolocation / WebXR capability check
  ├── Corridor lab ────────> GET /api/corridor/sample -> scheduling simulator
  ├── Drift monitor ───────> POST /api/drift ───────> synthetic drift experiment
  └── Benchmarks ──────────> /api/model/status and /api/benchmarks

FastAPI (app.py)
  └── sentinelx package (src/sentinelx/)
       ├── service.py / delay_model.py / ood.py / risk.py
       ├── fusion.py / corridor.py / drift.py
       └── realdata.py / archive_bundle.py / data.py
~~~

## Browser boundary

The home page uses public/index.html for passengers. The separate lab opens public/lab.html. ETA, fusion, corridor, drift, health and model operations call the API. Camera object detection is deliberately separate: TensorFlow.js and COCO-SSD run inside the browser tab and camera frames are not sent to the FastAPI API. Geolocation remains a local browser observation. The WebXR feature checks depth-sensing availability but does not ingest depth maps into the prediction model.

## Backend boundary

- app.py defines request schemas and the public HTTP routes.
- src/sentinelx/service.py loads the installed model bundle or the explicit fallback.
- delay_model.py, ood.py and risk.py implement the synthetic baseline and review signals.
- fusion.py, corridor.py and drift.py implement isolated research experiments.
- realdata.py audits labelled archive contents and trains quantile models.
- archive_bundle.py expands nested private ZIP input safely for the Kaggle workflow.

## Prediction model variants

The lab endpoint `/api/predict` can run a synthetic demonstration model. The passenger endpoint `/api/v7/arrival` uses the exported LightGBM model. An authorized user-data model is loaded only when the expected model artifact exists and passes the service's model checks. The browser's COCO-SSD camera model is an entirely separate object detector and is not used by ETA prediction.

## Important omissions

The tracker displays RailRadar reports for passenger information. RailAI has no access to signalling, interlocking or train controls. The corridor simulator is an abstract single-resource experiment and omits real operational constraints.

## Passenger request path

```mermaid
flowchart TD
    A[Web or Android] --> B[FastAPI routes]
    B --> C[Live cache and quota]
    B --> D[Historical summaries]
    C -->|Miss| E[RailRadar adapter]
    C -->|Hit| F[Freshness check]
    E --> G[Arrival correction]
    G --> H[Tracking state]
    F --> A
    H --> A
    D --> A
```

The provider adapter validates responses in [railradar.py](../src/sentinelx/railradar.py). [live.py](../src/sentinelx/live.py) coordinates quota reservations and state. The [browser client](../public/tracker/client.js) retains at most six historical summaries in memory. Mobile users can view the timetable before loading map dependencies. Opening the map or starting a ride requests the map library. If the map cannot load, the timeline remains usable.
