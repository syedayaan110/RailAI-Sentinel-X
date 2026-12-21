# RailAI Sentinel X: beginner walkthrough

## Try the passenger app first

1. Visit the [tracker](https://railai-sentinel-x.vercel.app). The sample lets you explore without spending a live request. A train number and the date it left its first station identify a journey.
2. Use **History**, train 12002 and station LAR. Read the sample count and median. If a train normally runs 15 minutes late, that describes previous journeys. It does not prove it is late today.
3. Enter the number on your ticket and tap **Track train**. Compare the timestamp, last station, next stop and map. Live data can be delayed or unavailable. Confirm important changes at the station.
4. Choose **Start ride** on board to measure your own movement. Your phone can move differently from the selected train. Tap **Stop** to clear the current ride. [Install the Android preview](../mobile/android/README.md) or add the website to your home screen.

### Explaining the engineering in an interview

A simple way to predict the next stop is to assume the current delay will carry forward. RailAI asks how much time similar journeys gained or lost before their next station. It learned that change using dated stops. If a train departs 13 minutes late and the model expects another 0.4 minutes lost, the estimate is 13.4 minutes late. There is still uncertainty.

To measure performance the team simulated a forecast using only information known at departure, then compared the estimate with a later arrival. Older journeys trained the model and newer ones tested it. On 185,240 held-out legs, carrying the delay forward missed by 9.32 minutes on average. The trained model missed by 6.68 minutes. Both early and late errors count. The result covers a selected archive. The live website can disagree with the provider, and neither forecast should override an official announcement.

A separate learning step remembers the first live prediction and scores it when someone checks the same train after it arrives. It needs persistent storage to retain progress across server restarts. Weather, delays and unusual stops alone do not establish a cause. See [how to reproduce the experiments](DATASETS.md).

The remaining chapters cover the lab, installation and API exercises.

[Project home](../README.md) | [Documentation index](INDEX.md) | [Feature guide](FEATURES.md)

## 1. What is this project?

Suppose you want to estimate the delay of a train on an imaginary journey. Instead of guessing a single number, RailAI experiments with an estimated delay and a range of plausible delays. The research lab uses simulated journeys. The [train tracker](TRACKER.md) can also display RailRadar reports. It does not control trains or provide safety decisions.

This started as an internal hackathon team project. See [project credits](../README.md#attribution-and-limitations) and [release history](RELEASE_PROVENANCE.md).

| Term | Simple meaning |
| --- | --- |
| Synthetic data | Artificial examples created using mathematical rules and noise. |
| Feature | An input, such as journey distance or weather. |
| Model | A mathematical system that learns patterns from examples. |
| Regression | Estimating a number, such as minutes of delay. |
| ETA | Estimated time of arrival. |
| MAE | Mean absolute error: average size of a prediction mistake. Lower is better. |
| Prediction interval | A range around the central estimate; not a guaranteed outcome. |
| Calibration | Adjusting the interval using separate example data to improve coverage. |
| API | A way for software to send requests and receive structured results. |

## 2. Try the browser interface without installation

Open the [public demonstration](https://railai-sentinel-x.vercel.app). The hosted snapshot may differ from main; see [deployment history](DEPLOYMENTS.md). If unavailable, use the local steps below.

1. Choose Research Lab and open the Model Status/Benchmarks area. Read whether the model is synthetic.
2. Open the ETA lab. Enter an imaginary journey, such as 100 km, clear weather and medium congestion.
3. Submit the prediction. Look for lower, median and upper delay estimates. Exact values depend on model version and inputs.
4. Change one input, such as weather, and compare the new output. A change is not proof of a real-world causal effect.
5. Open the corridor lab to explore simplified scheduling policies on a generated scenario.
6. Open the drift monitor to see an experiment with changing synthetic data distributions.
7. Optionally try Camera AI, following the permission and privacy notes below.

### What each feature means

| Feature | What you can explore | What it is not |
| --- | --- | --- |
| ETA lab | Estimated delay and uncertainty | Live train tracker |
| Sensor fusion | Example speed readings with confidence and age | Verified railway sensor integration |
| Corridor lab | Synthetic scheduling comparison | Operational dispatch system |
| Drift monitor | Simulated change in input distribution | Live railway monitoring |
| Camera AI | Common-object detection in the browser | Certified track-hazard detector |
| Device hub | GPS permission and depth capability checks | Continuous LiDAR stream into the model |
| Benchmarks | Recorded model metrics and provenance | Real-world accuracy guarantee |

Read [feature details](FEATURES.md) for more.

## 3. Install on your computer

Use [Python 3.12](https://www.python.org/downloads/) (the package supports 3.12–3.14), [Git](https://git-scm.com/downloads) and a browser. You do not need a GPU, real dataset or API key for the ordinary local synthetic demo.

### Windows PowerShell

~~~powershell
py -3.12 --version
git --version
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
cd RailAI-Sentinel-X
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app:app --reload --port 8000
~~~

### macOS or Linux

~~~bash
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
cd RailAI-Sentinel-X
python3.12 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m uvicorn app:app --reload --port 8000
~~~

Run commands from the folder containing app.py and pyproject.toml. If you do not use Git, download the ZIP from the Code menu, extract it and start in that folder instead.

A virtual environment keeps this project's packages separate. FastAPI serves the application; Uvicorn runs the local web server. Keep the terminal open. Open http://127.0.0.1:8000 in a browser, and press Ctrl+C in the terminal when finished.

## 4. Try an actual API request

You don't need to write any code to use FastAPI's interactive API documentation.

1. Open http://127.0.0.1:8000/docs.
2. Expand GET /api/health, click Try it out and Execute. Expect status "ok" and environment "synthetic-demo" when no valid private model is installed.
3. Expand GET /api/model/status and execute to inspect model provenance.
4. Expand POST /api/predict and click Try it out.
5. Replace the request body with this fictional journey:

~~~json
{
  "distance_km": 100,
  "weather": "Clear",
  "day_of_week": "Monday",
  "time_of_day": "Day",
  "train_type": "Express",
  "congestion": "Medium",
  "visibility_km": 20,
  "upstream_delay_min": 0,
  "initial_delay_min": 0
}
~~~

6. Execute. A successful response should include prediction.delay_p10_min, delay_p50_min, delay_p90_min, interval_width_min, model and notice. It also includes risk and out-of-distribution information (whether inputs differ from familiar patterns). Without scheduled_eta the ETA window is null.
7. As a harmless validation exercise, change distance_km to -1. Expect HTTP 422, indicating invalid input. Restore the valid value afterward.

P50 is the middle estimate; P10 and P90 are lower and upper quantile-style estimates. An interval can miss the true value. The public model applies a calibration correction; do not interpret the endpoints as guaranteed arrival bounds. [Request schema](../app.py) | [Prediction service](../src/sentinelx/service.py).

## 5. Understand the recorded benchmark

Across five simulated runs, each with 5,200 generated journeys, 3,120 rows fit the models, 1,300 calibrate intervals, and 780 assess performance.

| Predictor | Average MAE |
| --- | ---: |
| Always predict the training median | 9.60 min |
| Linear regression | 4.29 min |
| Boosted median | 4.44 min |

If actual delay is 12 minutes and a model predicts 9, absolute error is 3 minutes. MAE averages such errors.

The observed average interval coverage increased from 72.1% to 80.5% after correction. This means about 80.5% of the held-out simulated observations fell inside the corrected intervals. It does not mean 80.5% accuracy for Indian Railways. Linear regression performed best here partly because the simulation contains linear terms.

To reproduce the recorded setup, use a fresh Python 3.12 environment and follow [benchmark methodology](BENCHMARKS.md#reproduce-the-comparison). Example Windows commands from the root:

~~~powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]" "numpy==2.3.5" "scikit-learn==1.8.0"
.\.venv\Scripts\python.exe scripts/benchmark_synthetic.py
.\.venv\Scripts\python.exe -m pytest tests/test_demo_evaluation.py
~~~

On macOS/Linux substitute .venv/bin/python. Compare results with [recorded JSON](results/synthetic.json); values can change with environment or code.

## 6. Explore the code in order

1. [public/lab.html](../public/lab.html) holds the research interface. [public/index.html](../public/index.html) contains the train tracker.
2. [app.py](../app.py): validates input and exposes endpoints.
3. [service.py](../src/sentinelx/service.py): selects model and constructs the response.
4. [data.py](../src/sentinelx/data.py): generated journeys and encoding.
5. [delay_model.py](../src/sentinelx/delay_model.py): prediction and calibration.
6. [test_demo_evaluation.py](../tests/test_demo_evaluation.py): checks synthetic evaluation.
7. [Architecture](ARCHITECTURE.md) and [model card](MODEL_CARD.md): full context.

Browser → FastAPI request → validated features → prediction service → model → response displayed in browser.

## 7. Camera and device experiments

Open Camera AI and press Start camera + AI only if you want to use the camera. The browser asks for permission, downloads TensorFlow.js and COCO-SSD weights, then performs general object detection inside the tab. Use an ordinary object in a safe room. Stop the camera when done. It is not trained or validated for track defects or railway hazards. Do not test on active tracks.

GPS displays coordinates locally after permission. LiDAR/depth is a browser/device capability check, not a functioning railway depth-data pipeline. These optional features require compatible browser/hardware and permissions; camera models need network access on first load.

## 8. Tests, troubleshooting and next steps

With the server stopped, run:

~~~powershell
.\.venv\Scripts\python.exe -m compileall -q app.py src tests
.\.venv\Scripts\python.exe -m pytest
~~~

For macOS/Linux, substitute .venv/bin/python. See [CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml).

| Problem | First check |
| --- | --- |
| Python version mismatch | Use 3.12, 3.13 or 3.14, preferably 3.12 for reproduction. |
| Module not found | Run pip install -e ".[dev]" with the same virtual-environment interpreter. |
| Port 8000 busy | Stop the other server or choose another free port and update the browser URL. |
| API returns 422 | Check numeric ranges, required fields and exact spelling of accepted categories. |
| Camera does not start | Check permissions, supported browser, secure context and CDN access. |
| No real-data model | Expected for the public synthetic demo. |

The private-data trainer is an advanced path, not necessary for beginners. Read [data policy](../data/README.md) and [data pipeline](DATA_PIPELINE.md) first. Use only authorized data; don't upload private archives. See [safety](SAFETY_AND_VALIDATION.md), [contributing](../CONTRIBUTING.md) and [issues](https://github.com/syedayaan110/RailAI-Sentinel-X/issues). Report what you expected and observed, without confidential information.

The guide is based on current source and recorded tests. It is not a fresh live deployment or hardware validation. Existing licensing and attribution remain unchanged.
