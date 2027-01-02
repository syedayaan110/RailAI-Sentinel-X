# Release notes

## Journey details and more precise answers · 3 January 2027

- Compare two stops on the same service, including overnight sections. See distance left, stops ahead, peak arrival delay and time recovered on the displayed run.
- Ask about individual station delays, stopping times, average speed and running days. Follow-ups can refer to the next stop, a chosen station or the destination.
- Show the current estimate first. The separate departure forecast and its interval are available on demand. Withhold expired predictions and stale upcoming platforms.
- Reuse the dated report for current-run lookups, reuse recently matched names in memory and avoid loading sharing settings until the journal opens.
- Added tests for multilingual questions, service changes, missed stops, conflicting dates, historical summaries and report expiry.

## Ask RailAI · 2 January 2027

- Look up a name or number by text or voice, choose the correct direction and listen to the result in English or Hindi.
- Ask about a stop, delay, location, trip duration, route or platform. The assistant uses the displayed report for follow-ups and separates estimates from archived observations.
- Show running days, return service and coach order when the report provides them. The directory shares the live tracking budget and caches matching names.
- Added browser tests for speech, microphone denial, stale reports and multiple matches. Updated the offline app files and passenger guides.

## Passenger tracker · 2 January 2027

- Play, pause and step through the sample journey. Reaching the last stop shows the final arrival and makes the trip replayable.
- Choose **My stop** to follow an arrival across report refreshes, see intervening calls and jump to station history.
- Search by station pair in travel order with keyboard navigation. Suggestions show the matching station codes.
- Follow the route on an interactive diagram when map tiles are unavailable. Updates preserve the viewed route and archive filters.
- Updated the Indian flag, day and night train scenes, reduced motion support, web app shortcuts, offline files, documentation and screenshots.
- The Android preview loads this dashboard from the website. The signed APK and bundled prediction model are unchanged.

## 7.0.1 preview

- Android and web reject high speed spikes when precise fixes indicate no movement.
- Low-volume tracking supports private snapshots and an independent storage check.
- The [128-service evaluation](docs/RELEASE_PROVENANCE.md#701-validation) leaves the existing prediction model in place.
- The new Android package can be installed alongside the earlier preview.

## 7.0.0 · 21 December 2026

[Web app](https://railai-sentinel-x.vercel.app/) · [Source release](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/bba6758b85e17b3c2b9d42b78a8bbfc8ca848ca8) · [Android installation](mobile/android/README.md) · [Release downloads](https://github.com/syedayaan110/RailAI-Sentinel-X/releases)

* The passenger tracker is now the home screen. The previous lab remains at /lab. The FastAPI build preset serves both static content and API endpoints.
* Search by number, find historical services, explore a Leaflet route, check provider freshness and compare upcoming stops. Saved trip information is marked separately.
* The onboard gauge measures device speed with opt-in location. SHIELD detects sustained stops, compares saved local events and estimates remaining time for supported scheduled station halts.
* The new training pipeline generates the searchable archive and next-stop model. The independent online correction scores subsequent observations before adjusting future predictions.
* The Android 11+ preview adds a native, time-limited foreground ride service. Browser installation and offline shell caching are available separately.
* Optional research reporting and withdrawal endpoints have automated tests. Uploads remain disabled on temporary storage. See [limitations](docs/ROADMAP.md).

The release passed local Python, Node and JVM calculation checks. GitHub Actions passed on Python 3.12 and 3.14. The preview and production both returned an actual Kerala Express report and a separate RailAI estimate. Device installation, battery drain, cell behavior and field accuracy remain unverified.

## 30 December 2026 · Passenger web and API update

- Added versioned live routes alongside existing client URLs and aggregate arrival error monitoring.
- Recheck freshness on cached reads, reject out-of-range provider coordinates and suppress inconsistent historical platform favorites.
- Load maps on demand on mobile and detect repeated zero-speed readings that disagree with precise movement. Verify phone behavior on actual journeys before relying on the estimates.
- Test both API paths, archive failures, GPS regressions and offline map fallback. The passenger model and native APK are unchanged.
