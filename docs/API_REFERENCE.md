# Passenger API reference

Open the [interactive schema](https://railai-sentinel-x.vercel.app/docs) for constraints and response types. Use a local host for development, including experiments with the research routes. The hosted RailRadar allocation is shared.

| Route | Request and meaning |
| --- | --- |
| GET /api/health | Application version. The environment field describes the separate lab. |
| GET /api/live/config | Credential presence, storage mode and cache lifetime. |
| POST /api/live/track | JSON {"number":"12002"} with optional "start" in YYYY-MM-DD. Check trip.isLive, trackingMode, lastUpdatedAt, learning.fresh and cached before interpreting a report. arrival_model can be null. |
| GET /api/v7/search?q=GWL&destination=LAR | Up to 12 archive matches in travel order. |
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
