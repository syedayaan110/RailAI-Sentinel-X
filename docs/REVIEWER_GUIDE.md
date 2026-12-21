# Review RailAI Sentinel X 7.0

[Web app](https://railai-sentinel-x.vercel.app/) · [Beginner walkthrough](BEGINNER_GUIDE.md) · [Release files](https://github.com/syedayaan110/RailAI-Sentinel-X/releases) · [Automated checks](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

## Five minutes in the browser

You can verify the following without a RailRadar key or location access.

1. Open the tracker. The **Sample data** label identifies the example. At Gwalior Jn, the scheduled 09:08 and estimated 09:20 explain the displayed 12-minute delay.
2. Choose **History**, enter **12002**, select **Load history**, then choose **LAR · Lalitpur** and **30 days**. The archive ending 1 September 2026 has 29 reports in that window. Compare the 17-minute median with the 18.21-minute average. [Inspect the source response](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR).
3. Check the [deployed passenger model](https://railai-sentinel-x.vercel.app/api/v7/model) and [try a prediction](BEGINNER_GUIDE.md#try-a-prediction-without-coding). The estimate concerns one leg after a departure. In a live search, missing or stale inputs can prevent a separate RailAI estimate.
4. Compare the [held-out results](results/runs.json) with the [benchmark explanation](BENCHMARKS.md). On 185,240 test legs, LightGBM averaged 6.68 minutes of absolute error versus 9.32 minutes for carrying the previous delay forward. XGBoost scored 6.49 minutes offline. The serving bundle uses the best validation result among the designated compact candidates.

## Reproduce the software checks

From a fresh checkout with a Python 3.12–3.14 virtual environment activated and Node 22 or later, run

```bash
python -m pip install -e ".[dev]"
python -m pytest
node --test tests/onboard.test.cjs
python -m uvicorn app:app --port 8000
```

Open [the local API explorer](http://127.0.0.1:8000/docs). Follow the [browser test instructions](QUICKSTART.md#optional-browser-regression-test) to check the mobile and desktop flows. The [Android guide](../mobile/android/README.md) covers installation, permissions and device tests still needed.

## Trace an observation

| Question | Evidence |
| --- | --- |
| What makes a live report eligible? | [Provider adapter](../src/sentinelx/live.py) and [freshness tests](../tests/test_live.py) |
| What inputs does the forecast use? | [Training](../training/benchmark.py), [inference](../src/sentinelx/passenger.py) and [model checks](../tests/test_passenger.py) |
| How do later arrivals affect the correction? | [Arrival scoring](../src/sentinelx/arrival.py) and [storage limits](TRACKER.md) |
| What happens to phone readings? | [Device tracking](GPS_TRACKING.md), [privacy controls](PRIVACY.md) and [motion tests](../tests/onboard.test.cjs) |
| What does the archive cover? | [Sources and reconstruction](DATASETS.md), [data policy](../data/README.md) and [model limitations](MODEL_CARD.md) |

The [earlier synthetic comparison](BENCHMARKS.md#reproduce-the-comparison) remains reproducible in the research lab. Keep its results separate from passenger forecasts. Physical Android testing, future live accuracy, cross-instance learning and unscheduled halt validation remain open. See [roadmap](ROADMAP.md) and [safety boundaries](SAFETY_AND_VALIDATION.md).
