# Passenger API reference

Open the [interactive schema](https://railai-sentinel-x.vercel.app/docs) for constraints and response types. Use a local host for development, including experiments with the research routes. The hosted RailRadar allocation is shared.

| Route | Request and meaning |
| --- | --- |
| GET /api/health | Application version. The environment field describes the separate lab. |
| GET /api/live/config | Credential presence, storage mode and cache lifetime. |
| POST /api/v7/live/names | JSON `{"name":"kerala"}` returns up to 12 matches with `number`, `name`, `from_name` and `to_name`, plus a top-level `cached` flag. |
| POST /api/live/track | JSON {"number":"12002"} with optional "start" in YYYY-MM-DD. Check trip.isLive, trackingMode, lastUpdatedAt, learning.fresh and cached before interpreting a report. arrival_model can be null. |
| GET /api/v7/search?q=GWL&destination=LAR&route_only=true | Up to 12 services with both stops in travel order. Each match includes the two codes in `segment`. Omit `route_only` for a train number or train name search with an optional destination filter. |
| GET /api/v7/model | Archive revision, next-halt model, held-out errors and interval radius. |
| POST /api/v7/arrival | Next scheduled arrival delay in minutes, lower and upper estimates, delay change, model version. |
| GET /api/v7/history?train=12002&station=LAR | Summary windows, recent stops, platform counts and dwell histogram. Omit station for all archived stops. |
| GET /api/v7/records?train=12002&station=LAR&start=2026-03-01&end=2026-03-07 | Source-backed dates, inclusive, up to 366 days apart, page starts at 1, 20 rows per page. Files over 18 MB are declined. |
| GET /api/v7/station?station=LAR | Compare services at a station. Add previous to filter the inbound section and obtain changes in delay. |
| GET /api/v7/platform?train=12002&station=LAR | Historical shares with at least 20 observations. |
| GET /api/v7/halt?train=12002&station=LAR&elapsed=1 | Conditional remaining minutes and two-minute resumption frequency with at least 15 longer stops. |
| /api/v7/research | See [consent, tokens and deletion](CONTRIBUTIONS.md). |

### Read a station history

Open the [12002 response for Lalitpur](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR). The route’s `end` is 1 September 2026. The last recorded stop, `stops.LAR.last`, is 31 August. Use the route end when interpreting the 30-day window.

| Field under `stops.LAR` | Meaning | Example |
| --- | --- | --- |
| `windows["30"][0]` | Reports in the window | 29 |
| `windows["30"][1]` | Mean arrival delay in minutes | 18.21 |
| `windows["30"][2]` | Median arrival delay in minutes | 17 |

The last row of `records` gives scheduled and actual times in minutes from midnight. On 31 August arrival was due at 11:42 (702) and recorded at 11:48 (708). Departure was at 11:52 (712), after a four-minute stop.

### Try a local inference without a provider key

```bash
curl -s http://127.0.0.1:8000/api/v7/arrival -H 'Content-Type: application/json' -d '{"departure_delay":13,"scheduled_minutes":40,"distance_km":55,"departure_hour_ist":10,"origin_date":"2026-03-01"}'
```

The 7.0.0 bundle yields 13.4 minutes, with a range from 3.9 to 23.0. Scheduled minutes run from the previous departure to the next arrival. All calendar features use Indian Standard Time. The date is the departure day at origin.

A missing train can produce 404. A lookup in progress can produce 409. Invalid formats or ranges use 422. Budget exhaustion uses 429. Upstream failures can produce 502, 503 or 504. Check the detail field and wait before retrying. No client needs to supply the RailRadar API credential.

## 7.0.1 compatibility

Existing v7 paths keep their request formats. `GET /api/live/storage` initializes a schema marker if absent, then reads it in another transaction. It returns the storage mode and a boolean verification result. HTTP 503 indicates an unavailable or inconsistent store. No train lookup or passenger record is necessary. The model file retains its own version.

PostgreSQL takes precedence when RAILAI_DATABASE_URL is present. On Vercel a private BLOB_READ_WRITE_TOKEN enables the small snapshot backend. It keeps the quota counter, cached train feed and arrival statistics across cold starts. Overwrites require a matching ETag. Conflicting requests fail with 503 and callers may retry later. Do not attach a public store. Preview and production use distinct paths in the same store. Restrict deployments to trusted contributors. Snapshots are capped at 4 MB. Use PostgreSQL before scaling the service or enabling passenger research. No research reports are accepted on the snapshot backend.

## Versioned live tracker

The same handlers serve `/api/v7/live` and `/api/live`. They share the quota ledger, cache and forecasts. Interactive request and response schemas are generated at [/docs](https://railai-sentinel-x.vercel.app/docs). The public web client uses the versioned path. Existing clients can keep their current URLs.

| Method | Path under either prefix | Behavior |
| --- | --- | --- |
| GET | /config | Credential presence, storage mode and refresh interval |
| GET | /storage | Check the state marker across transactions |
| GET | /accuracy | Aggregate baseline and candidate mean absolute error in minutes, overall and over the last 50 matched observations |
| POST | /names | Submit a train name of 3–76 characters with at least three letters. Matches are cached for one hour, empty results for five minutes and provider errors for a minute. Name searches and reports share the same rate limits. |
| POST | /track | Send a JSON object with a five or six digit `number` string and optional ISO departure date `start`. The body limit is 2 KiB. |

The optional `trip.train` fields are `type`, `runDays`, `returnTrain` and `coachPosition`. Values may be missing or null. Coach order is a service-level hint. The API does not determine the exact point on the platform where a coach will stop.

The accuracy report measures the adaptive arrival correction on revisited stops. It excludes simulated reports. Only a later observed arrival can label a stored forecast. A null error means there are no matched observations. Older deployments have lifetime statistics only. The correction stays off until at least 20 recent labels exist and improves on the baseline in both windows. This sample depends on which trains passengers revisit. It cannot establish systemwide accuracy or validate the separate LightGBM predictor.

The historical platform endpoint sorts counts and returns `signal`. At least 20 recorded assignments and a 95% Wilson lower bound above 50% are required to highlight a historical majority. Split histories are labelled mixed. The score describes the archive. Always confirm the current platform locally.

The weekly job reads storage health and checks the scorecard without requesting a live trip. For rollback, revert the web client with its service worker and backend together. Keep the private storage connection and quota ledger intact. If an older build lacks the versioned routes, use the original URLs until the browser reloads.
