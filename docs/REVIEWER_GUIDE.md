# Reviewer guide

A ten-minute reproducibility check for the RailAI research prototype. No private railway data or credentials are needed.

[Reproduce the five-run comparison](BENCHMARKS.md#reproduce-the-comparison) to see where a linear baseline outperforms the boosted median and how well the corrected intervals cover held-out targets.

## Recorded verification

On 12 December 2026 (UTC), [GitHub Actions run 49017695084](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/49017695084) tested commit `b773df45843257fcadee871e244df75366568243`.

| Environment | Result |
| --- | --- |
| Python 3.12, Ubuntu | 34 passed, 1 warning |
| Python 3.14, Ubuntu | 34 passed, 1 warning |

These are software tests, not railway field trials. Check [current CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml) for subsequent revisions.

## Reproduce the checks

From a fresh checkout with Python 3.12 or 3.14 in an isolated environment:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m sentinelx.cli benchmark
uvicorn app:app --port 8000
```

Visit the local [API documentation](http://127.0.0.1:8000/docs). Inspect `GET /api/model/status` before making predictions. In the API documentation, submit the following example to `POST /api/predict`:

```json
{"distance_km": 280, "weather": "Fog", "visibility_km": 4}
```

Check that the response returns ordered P10, P50 and P90 estimates. Change one input and compare the estimates; do not assume the direction or size of the change before observing it. The equivalent assertions are in [test_api.py](../tests/test_api.py).

## Code review map

| Question | Start here |
| --- | --- |
| How does the API validate requests? | [app.py](../app.py), [API tests](../tests/test_api.py) |
| How are synthetic estimates generated? | [delay model](../src/sentinelx/delay_model.py), [model card](MODEL_CARD.md) |
| How are private training archives handled? | [data pipeline](DATA_PIPELINE.md), [real-data tests](../tests/test_realdata.py) |
| What can the system not safely do? | [Safety and validation](SAFETY_AND_VALIDATION.md), [benchmark methodology](BENCHMARKS.md) |

## Next validation gate

Licensed labelled observations, prediction-time feature availability, chronological and route-held-out evaluation, and independent domain review are still required for real-world claims. This repository is not an operational railway control system. Report observed results separately from expected behavior.
