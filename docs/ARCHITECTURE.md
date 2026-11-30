# Architecture

RailAI Sentinel X is a compact browser research UI backed by a FastAPI service and a modular Python package. The current browser release is labelled V6.3; the Python API/package and supervised training pipeline retain the V6.2 implementation line.

~~~text
Browser UI (public/index.html)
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

The static UI is served by FastAPI from public/index.html. ETA, fusion, corridor, drift, health and model operations call the API. Camera object detection is deliberately separate: TensorFlow.js and COCO-SSD run inside the browser tab and camera frames are not sent to the FastAPI API. Geolocation remains a local browser observation. The WebXR feature checks depth-sensing availability but does not ingest depth maps into the prediction model.

## Backend boundary

- app.py defines request schemas and the public HTTP routes.
- src/sentinelx/service.py loads the installed model bundle or the explicit fallback.
- delay_model.py, ood.py and risk.py implement the synthetic baseline and review signals.
- fusion.py, corridor.py and drift.py implement isolated research experiments.
- realdata.py audits labelled archive contents and trains quantile models.
- archive_bundle.py expands nested private ZIP input safely for the Kaggle workflow.

## Prediction model variants

The default service can run the synthetic demonstration model. An authorized user-data model is loaded only when the expected model artifact exists and passes the service's model checks. The browser's COCO-SSD camera model is an entirely separate object detector and is not used by ETA prediction.

## Important omissions

There is no live train-position feed, signalling or interlocking integration, actuator/control endpoint, train movement authority interface or safety assurance case. The corridor simulator is an abstract single-resource experiment and omits real operational constraints.
