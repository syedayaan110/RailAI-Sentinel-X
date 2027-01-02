# Train tracker

The first screen displays an illustrative journey. It spends no RailRadar requests. For a live lookup, enter a five- or six-digit train number, including any leading zeros. Leave the date empty to let RailRadar pick the current run. For overnight services, choose the date the train left its origin in India. All times are IST.

Select a station to focus the map. A train marker requires coordinates from the provider. A line joining stations is schematic when track geometry is unavailable. A missing signal, simulated run or report older than 15 minutes is labelled separately. The platform and ETA can change. Confirm travel details with [Indian Railways](https://enquiry.indianrail.gov.in/mntes/).

## Replay and destination tracking

**Play demo** uses the ten local sample stops, advances every 3.2 seconds and pauses when the tab is hidden or a lookup begins. The sample timeline, marker and delay chart use the same step. Playback never sends the example to the live tracker.

**My stop** follows a station code and sequence on a single train number and departure date. The remaining count excludes the destination and skipped stops. Saved or stale reports fall back to the timetable for upcoming stops. The amber diamond marks the destination. **Stop history** opens the loaded archive for that stop when available. There are no background destination notifications.

For a route search, type **NDLS to BPL** or **New Delhi → Bhopal**. The two station codes in the suggestion identify the matching portion of the archived route. Select the result and press **Track train** to request a current report. A missing archive match can reflect incomplete records.

## Connect the data source

1. Obtain a personal noncommercial key from [RailRadar](https://railradar.in/pricing). Check the [terms](https://railradar.in/terms) and permissions before public use or retaining observations for training.
2. Install with `python -m pip install -e ".[dev]"`. For local use, put `RAILRADAR_API_KEY=your-key` in a private, ignored `.env.local`. Start `python -m uvicorn app:app --env-file .env.local`. Keep the key out of client code, screenshots and commits.
3. On Vercel choose the FastAPI preset with app.py, add the sensitive variable to the appropriate environment and redeploy that branch. Preview and Production have separate settings. GET `/api/live/config` reports presence and storage mode without calling RailRadar. A configured flag only means a key is present.
4. Check a known running train against the provider. Watch for the report timestamp, the correct origin date, the position and a future halt. For a second observation, refresh after the train has arrived and the five-minute cache has expired.

The browser sends a JSON POST to `/api/live/track`, for example `{"number":"12002"}`. A cache miss makes one authenticated [v1 live request](https://railradar.in/docs/live-train-status) including geometry and station coordinates. An error leaves the previous trip on screen. Automatic refresh is opt-in and pauses in hidden tabs. It uses up to 12 calls per hour per trip. Bookmarks store train numbers and names on the device. Leaflet loads from unpkg and map tiles load from OpenStreetMap, which receive normal browser requests for the displayed area.

## Storage and budget

- **Local** uses SQLite under `.railai/` by default. Set `RAILAI_STATE_DIR` to a private persistent path on a single host.
- **Shared** uses a dedicated PostgreSQL database when `RAILAI_DATABASE_URL` is set. Provide a secure connection string with TLS and permission to create and update `railai_live`. Use a separate database for tests. A transaction lock protects quota reservations and model updates across instances. Database failure stops live requests.
- **Private Blob** is active on the public tracker. Connect a private Vercel Blob store to provide the server-only `BLOB_READ_WRITE_TOKEN`. The tracker uses this backend on Vercel when the PostgreSQL setting is absent. It keeps the quota counter, cached reports and arrival statistics in a JSON snapshot capped at 4,000,000 bytes. Production and preview use separate paths. A failed read, conflicting write or oversized snapshot stops the request with HTTP 503. This backend is intended for low traffic. It does not enable passenger uploads.
- **Temporary** uses Vercel's instance-local /tmp when neither store is configured. Restarts lose learning and counters. Different instances cannot coordinate. Configure shared storage before relying on long-term learning or a shared quota limit.

Check [storage health](https://railai-sentinel-x.vercel.app/api/live/storage) before using live tracking. The endpoint checks a marker in separate transactions without a RailRadar request. The public deployment should report `private-blob` and `verified: true`. This check does not measure provider availability. Before switching stores, account for outstanding quota usage and migrate required state separately. The application does not copy snapshots into PostgreSQL automatically.

Each store caps requests at 20 per rolling minute and 480 per rolling 31 days. Failures count too. Other applications, separate instances and past use of the key can exhaust the account earlier. The provider dashboard is authoritative. The free pilot can exhaust its allocation. Limit access and arrange a suitable plan before wider rollout. Anyone with access to this app can consume its budget. No background crawler runs.

## What learns

The live model is independent of the synthetic lab. RailRadar uses the same time field for both predicted and observed arrivals. For each upcoming halt with a fresh real-time signal, the server saves its first forecast. It uses the provider ETA where available, otherwise scheduled arrival plus current delay. Only a later, explicitly observed arrival on the same train, origin date, station, sequence and schedule can score it. The arrival must follow the forecast and precede or equal the report and server time. A completed trip can supply labels. Sample and simulated records never update weights.

An online ridge regression estimates the baseline error in minutes from horizon, current delay, source and an intercept. Each arrival is scored once before updating sufficient statistics. The target is clipped to ±30 minutes for fitting and corrections to ±15 minutes or less for near arrivals. Raw errors remain unclipped for evaluation. After 20 matched arrivals, corrections are shown only while cumulative candidate mean absolute error is lower than baseline MAE. This is an experimental pooled estimate. Performance can vary by route and can deteriorate. No guaranteed improvement or independent real-world accuracy measurement is implied.

Only revisited journeys can teach the model. Snapshots expire after five minutes, forecast records after ten days of inactivity and expired rows are removed on subsequent access. Aggregate weights and errors persist with the database. To reset learning, stop the app and remove the `model` and `run:%` rows from the dedicated table, leaving request counters intact. The API accepts no client-submitted training labels.
