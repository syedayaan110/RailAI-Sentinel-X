# Architecture

RailAI Sentinel X v6.1 is a modular research/demo application with a FastAPI service layer and a static browser UI.

```text
Browser UI
  ├── ETA request ──> synthetic quantile model ──> OOD guard ──> heuristic review factors
  ├── sensor readings ──> range / age / disagreement gates ──> confidence-weighted fusion
  ├── sample train requests ──> FCFS / Priority / Smith / bounded Look-ahead simulator
  └── synthetic residuals ──> sequential drift monitor

FastAPI routes: /api/health, /api/predict, /api/fusion, /api/corridor, /api/drift, /api/benchmarks
```

The quantile model is fitted to a deterministic synthetic generator. A held-out calibration partition supplies a split-conformal correction for the P10/P90 band. This is an educational demonstration of uncertainty handling; it does not estimate the performance of a railway system.

The corridor simulator schedules at most eight requests on a single abstract resource. It has no signalling, block sections, route conflicts, platform constraints, crew or rolling-stock constraints, safety interlocking, timetable recovery rules or operational dispatch interface.
