# RailAI Sentinel X 7.0.1

[Open the tracker](https://railai-sentinel-x.vercel.app/) · [Ask RailAI](https://railai-sentinel-x.vercel.app/#ask) · [Download Android preview](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/download/v7.0.1-preview1/RailAI-7.0.1-Android.apk) · [7.0.1 release and checksum](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/tag/v7.0.1-preview1) · [API explorer](https://railai-sentinel-x.vercel.app/docs) · [Beginner guide](docs/BEGINNER_GUIDE.md) · [Privacy](docs/PRIVACY.md)

[![CI](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml/badge.svg)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml) · [![Python coverage gate](https://img.shields.io/badge/Python_coverage_gate-95%25-087f8c)](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/workflows/ci.yml)

If a train leaves a station 20 minutes late, will it still be 20 minutes late at the next stop? RailAI lets you compare the latest reported delay with a forecast for the next arrival. You can also follow the train on a map, check past journeys and measure speed from your phone. The website and Android preview share the same passenger dashboard.

[![RailAI demo for 12002 with Lalitpur selected, two intervening stops and the interactive route diagram](assets/passenger.jpg?v=4)](https://railai-sentinel-x.vercel.app/#board)

[Mobile night view](assets/phone.jpg?v=4) · [Archived Kerala Express report, 21 December 2026](assets/kerala.jpg?v=2)

## Ask RailAI

Type **Kerala Express** or tap the microphone and say **one two zero zero four**. Pick the direction if several trains match. Read the report or tap **Listen**. You can follow up with “Where is it now?”, “Which platform?” or “कितनी लेट है?” Switch to **हिन्दी** for Hindi speech and replies.

[![Ask RailAI answers a question about Lalitpur using the sample journey](assets/ask-railai.jpg)](https://railai-sentinel-x.vercel.app/#ask)

A small classifier in your browser recognizes questions about the train, stops, progress and delays. Replies use timetable, tracking and archive data, including the report time and any service notices. Voice features depend on browser support. See the [walkthrough](docs/BEGINNER_GUIDE.md#ask-about-a-train) and [privacy guide](docs/PRIVACY.md).

## Compare stops and track delay recovery

Open [Journey details](https://railai-sentinel-x.vercel.app/#journeyFacts) and choose two stations in travel order. The sample from New Delhi to Lalitpur covers **501 km in 5 h 21 min** on the timetable. The comparison also shows intermediate stops, scheduled average speed and actual travel time when both timestamps are available.

[![Journey details, stop comparison and the delay history at Gwalior](assets/journey-details.jpg)](https://railai-sentinel-x.vercel.app/#journeyFacts)

Try “How far to Bina?”, “Delay at Lalitpur”, “ग्वालियर में कितनी देर रुकेगी?” or “Average delay at LAR over the last 7 days”. The assistant distinguishes the current report, recorded stops and historical averages. Open **Compare with the departure forecast** when available to see the earlier model estimate.

## Try it without a live lookup

1. [Open the sample](https://railai-sentinel-x.vercel.app/#board). Select **Lalitpur Jn** under **My stop**. The amber diamond marks Lalitpur on the progress line. The sample shows an expected arrival of **11:30 IST**, nine minutes behind schedule.
2. Press **Play demo**. Watch Gwalior and Jhansi pass before the train reaches Lalitpur. Pause or step through the route with the arrows. Only this illustrative trip moves on a timer.
3. Choose **Stop history** to compare Lalitpur with earlier runs. In the archive ending 1 September 2026, the 30-day window contains [29 reports](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR). The median arrival delay was **17 minutes**. [See the walkthrough](docs/BEGINNER_GUIDE.md#explore-past-journeys).

**Find a stop** lets you inspect other stations while keeping your destination on screen. On a phone, choose **Route map** → **Diagram** for a map without tiles. **Delay** charts recent observations. Copying a trip summary leaves your personal stop selection out.

## Try it on a journey

1. Enter the train number, keeping leading zeros. You can also type **NDLS to BPL**, choose an archive match and press **Track train**. For an overnight journey choose the date the train left its first station. A blank date lets RailRadar select the current run.
2. Check the report time and label. Select **My stop** to keep its arrival and platform in view across refreshes of the same run. On a phone, switch between the station list and map. Tap a station to locate it. Times are IST.
3. Tap **Start ride** for your own [speedometer](docs/GPS_TRACKING.md). Allow location, keep the page visible and use **Stop** when finished. For Android background operation, see the [preview installation instructions](mobile/android/README.md).
4. Open **History** and try 12002 and LAR. Explore recent records, historical platform shares and typical delay. **Save trip offline** saves the displayed report and any loaded summary. The browser menu can install the website on Android or iPhone.

The pilot shares a limited RailRadar free account. Automatic refresh is optional and may use 12 requests per hour. Service availability depends on the provider, quota and internet access. Confirm changes with station staff or [Indian Railways](https://enquiry.indianrail.gov.in/mntes/). There is no affiliation with Indian Railways or guarantee of arrival time, platform or current position. Never use this app for railway operations.

## What the predictions mean

The main arrival time uses the live report when available. A separate LightGBM estimate predicts the next scheduled stop after a confirmed departure. It learns how much delay tends to change on a leg. Its six inputs are departure delay, scheduled travel minutes, distance, hour, weekday and month. A separate correction learns from later reported arrivals on revisited journeys. The [accuracy report](https://railai-sentinel-x.vercel.app/api/v7/live/accuracy) compares the same stops before and after correction. It requires at least 20 recent checks and lower error over both the last 50 and the full history. The public tracker saves the cache, quota counters and arrival statistics in a private snapshot. Check [storage status](https://railai-sentinel-x.vercel.app/api/live/storage) or read the [limits](docs/TRACKER.md#storage-and-budget).

| Historical comparison on 185,240 next stops in 2026 | Mean absolute error |
| --- | ---: |
| Predict the training median | 39.10 min |
| Carry the departure delay forward | 9.32 min |
| Deployed LightGBM | 6.68 min |
| XGBoost research comparison | 6.49 min |

The selected model reduced mean absolute error by 28.3% against carrying the previous delay forward in this test. Its historical 80% interval covered 80.09% of test arrivals. These results concern 92 selected services. They do not measure the accuracy of the live provider or of phone GPS. [Data and rebuild instructions](docs/DATASETS.md) · [Benchmarks](docs/BENCHMARKS.md) · [Model limits](docs/MODEL_CARD.md)

## How the system fits together

```mermaid
flowchart TD
    A[Web app or Android tracker] --> B[FastAPI on Vercel]
    B --> C[RailRadar with server credential]
    B --> D[Portable trees and archive summaries]
    B --> E[Cache and online error correction]
    F[Public dated observations] --> G[Local SQLite and training scripts]
    G --> D
    H[Phone GPS and OS network location] --> I[Local speed and halt detection]
    A --> J[Optional trip journal]
```

Python, pandas and scikit-learn handle cleaning and comparisons. The runtime evaluates exported trees without importing the training libraries. JavaScript and Leaflet power the browser interface. Android uses Java and platform location and sensor APIs. The older [research lab](https://railai-sentinel-x.vercel.app/lab) has a separate synthetic model and experiments. [Architecture](docs/ARCHITECTURE.md) · [History](docs/HISTORICAL_ANALYSIS.md) · [Contributions](docs/CONTRIBUTIONS.md)

## Run locally

Use Python 3.12–3.14 and Git. In a Linux or macOS terminal run

```bash
git clone https://github.com/syedayaan110/RailAI-Sentinel-X.git
cd RailAI-Sentinel-X
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m uvicorn app:app --reload --port 8000
```

Open http://127.0.0.1:8000. No API key is required for history, local inference or sample mode. Set a private server credential only for live train queries using the [tracker setup](docs/TRACKER.md). See the [API reference](docs/API_REFERENCE.md) for a prediction request and the [beginner guide](docs/BEGINNER_GUIDE.md) for Windows.

From an activated terminal in the same directory, run the checks with Python and Node 22 or later.

```bash
python -m pytest
node --test tests/onboard.test.cjs
curl -s http://127.0.0.1:8000/api/v7/model
```

[128-service evaluation](docs/RELEASE_PROVENANCE.md#701-validation) · [Verified release checks](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/52634668173) · [Tests](tests/) · [Training](training/) · [Backend](src/sentinelx/) · [Frontend](public/) · [Android](mobile/android/) · [Documentation](docs/INDEX.md) · [Five-minute review](docs/REVIEWER_GUIDE.md) · [Release notes](CHANGELOG.md) · [Roadmap](docs/ROADMAP.md)

## Attribution and limitations

We started RailAI as a team during the internal round of Smart India Hackathon 2026. I’m [Syed Ayaan](https://github.com/syedayaan110). I led the team, divided up the work and coordinated communication during the event.

[Release history](docs/RELEASE_PROVENANCE.md) · [Deployments](docs/DEPLOYMENTS.md) · [Earlier prototype](README-previous.md)

The history is derived from yadavsaurabh's Indian Railways runs dataset. [GPL v3 notice and source](training/NOTICE.md). Maps © OpenStreetMap contributors. Other existing proprietary demo terms remain unchanged. No new rights to private uploads are granted. The Android download is a signed preview with a temporary certificate. Testing on real journeys and validation of the long-term corrections remain open.
