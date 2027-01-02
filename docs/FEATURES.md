# Feature guide

## Passenger features in 7.0

Use the [tracker](https://railai-sentinel-x.vercel.app) for RailRadar status, opt-in refresh, route and station timeline, visible freshness, the next-stop model, bookmarks, saved trips, history filters, platform frequencies and optional research journals. The web speedometer and SHIELD run with location permission. The native Android preview provides a foreground ride service. Hindi labels are partial. See [privacy](PRIVACY.md) and [device support](GPS_TRACKING.md).

### Ask RailAI

The [assistant](https://railai-sentinel-x.vercel.app/#ask) takes text, spoken numbers and train names. A nearest-neighbour classifier uses word and character TF-IDF features from English, Hindi and Hinglish examples. It recognizes questions about the summary, location, arrival, delay, platform, stops, speed, history, running days, coach order, remaining distance, halt duration and journeys between two stations. It chooses which part of the report to explain. Arrival predictions use the existing models.

Submitting a name checks the train directory. If that fails, RailAI tries the local archive index. When several services match, choose one by number and direction. Submitting a number goes straight to the tracker. Selecting a topic reuses the displayed report. **History** reads archived arrivals. **Listen** uses the browser's speech engine.

Check the source label before using an answer. The sample is fictional. Reports can be stale and the running days and coach order can change. Ask RailAI cannot check a ticket, fare, PNR or available berths.

### Reading the numbers

- **Distance left** uses the latest distance when it fits the reported route. If only a reached stop is known, its code identifies the point the distance is measured from. No movement is inferred from the clock.
- **Time recovered** is the reduction from the highest recorded arrival delay to the latest recorded one. Early arrivals count as zero delay for this calculation. Two observations are needed. The largest change compares consecutive available observations, which can span missing reports.
- **Compare stops** uses scheduled departure at the first station and scheduled arrival at the second. The average speed includes intermediate stops. If either time is missing, the duration stays unavailable. Recorded travel time uses observed departure and arrival.
- **Halt time** distinguishes scheduled dwell, observed dwell and the median across archived visits. The archive can cover different dates from the live timetable.
- **History** accepts 7, 30, 90 or 365 days, or all archived dates. Each window ends at the archive cutoff. The 90th percentile describes past delays. A selected platform and the most frequent platform in the archive can differ.

The dashboard uses one current arrival estimate for each stop. The expandable comparison shows a separate forecast based on the previous departure. Stale reports keep confirmed times. Expired predictions and unconfirmed future platforms are hidden.

### Following a journey on the web

Use **Play demo** to move through the ten sample stops. Switch to another tab to pause automatically. **My stop** follows a destination while **Find a stop** lets you inspect any station. When the archive covers your selection, **Stop history** opens that station’s reports. The progress marker uses the latest reported distance or the last confirmed halt. **Diagram** connects stops with straight lines and works without map tiles. Select a dot to inspect a station. The station list stays available even when coordinates are missing.

**Delay** shows up to six recent observations. Refreshing the same train and departure date keeps your history filters. Use the copy button to share a summary of the displayed report. The train scene changes with the theme and respects your device’s reduced motion setting.

![Bhopal Shatabdi sample in night mode on a phone](../assets/phone.jpg?v=4)

## Preserved lab features

> **Previous deployment** [Launch RailAI Sentinel X](https://railai-sentinel-c53ydfbct-ayaan-hasan.vercel.app/). Homepage and backend health endpoint returned HTTP 200 on 21 December 2026. The backend reports synthetic-demo mode; individual features have not been exhaustively tested. See [deployment history](DEPLOYMENTS.md).

The sections below describe the [research lab](https://railai-sentinel-x.vercel.app/lab) preserved from V6.3. Its simulated experiments run separately from the passenger tracker.

## 1. ETA lab

Submits journey features to POST /api/predict. The service validates the request and returns the current prediction output. Check the Model Status/Benchmarks tab before interpreting it: the API may be using the synthetic demonstration model rather than a model trained on the user's data.

## 2. Sensor fusion

Submits example axle, GPS and vision readings to POST /api/fusion. The fusion module considers confidence, observation age, plausible ranges and disagreement. The screen's inputs are examples unless a sensor integration explicitly supplies actual readings.

## 3. Camera AI

The Camera AI tab provides:

- Start/stop camera and pause/resume inference.
- Rear/front camera selection when the browser exposes both.
- TensorFlow.js runtime and COCO-SSD MobileNet V2 loaded on demand.
- Per-frame object predictions with bounding boxes and class labels.
- Minimum confidence threshold and object-class filters.
- Detection count, approximate processing FPS and sorted object list.
- Save an annotated still frame to the local device.

**Processing and privacy:** detection runs inside the browser tab. This UI does not post camera frames to the FastAPI backend. TensorFlow.js and model weights are downloaded from the CDN on first use.

**Model boundary:** COCO-SSD is a general-purpose object detector trained on common COCO classes. It may identify people, trains, cars, buses, trucks, bicycles and other everyday objects when they are visible enough. It is not trained or validated to identify broken rails, signal states, track defects, stones, trespass risk or every possible obstruction. The filter labelled for rail-related objects is only a class filter; it does not turn COCO-SSD into a railway-specific model.

## 4. Device hub

- **GPS:** uses the browser Geolocation API after explicit permission. Coordinates are displayed locally and are not uploaded automatically.
- **LiDAR/depth:** checks whether the browser/device can start a WebXR immersive AR depth-sensing session. This is a compatibility check only; it does not stream a depth map into the delay model.
- **Local processing:** camera images are not uploaded by this UI; model weights are fetched from a CDN.

Device support depends on secure context, browser implementation, hardware and user permissions.

## 5. Corridor lab

Generates a synthetic single-track request list and compares simplified scheduling policies. It is an abstract experiment, not a timetable recovery or dispatch tool.

## 6. Drift monitor

Runs a seeded synthetic distribution-shift experiment. It demonstrates a monitoring concept and does not consume real live sensor residuals.

## 7. Benchmarks

Shows model status, provenance and available metrics. Do not compare synthetic-demo metrics with real-world railway performance. A user-data model must have a documented dataset, valid target and appropriate held-out evaluation.

## Safety boundary

RailAI provides passenger information and research tools. It does not control trains, signals, points, interlocking, brakes or movement authority. No detection result should be used to make safety-critical railway decisions.
