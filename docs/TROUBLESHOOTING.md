# Troubleshooting a journey

* **Sample data** appears until you search. Enter the five-digit number including zeros and check the origin day. A timetable or stale feed is insufficient to confirm the present location.
* **No report or 429** means the provider, plan or request budget may be unavailable. Wait before refreshing. The personal speedometer and packaged summaries work independently of a live lookup.
* **No arrival prediction** can mean there is no fresh observed departure, there is a disruption, or the result is already past. Verify the schedule and platform with station staff or [NTES](https://enquiry.indianrail.gov.in/mntes/).
* **No route or blank map** can mean coordinates are missing or the tile service is offline. Read the station list. The offline shell does not download map tiles.
* **No speed** can mean a coarse, old or unreliable position. Turn on precise location, check HTTPS, keep the web page visible and wait for a fix. Stop and start again after changing permissions.
* **No archive match** means the bundle has limited coverage. Search by number in the tracker. Historical names, routes and platform assignments change.
* **Installation problem** on iOS can often be resolved using Safari and Share → Add to Home Screen. Android users can install the website from the browser menu if the APK is unavailable.
* **Deployment works only at the homepage** may indicate a static-only build. Check the FastAPI framework setting, /api/v7/model, /docs and the actual lookup response. See [deployment history](DEPLOYMENTS.md).
