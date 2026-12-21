# Data and reproduction

RailAI 7 uses separate sources for live display, fitting, comparison and geography. A station name is useful for search. A 2017 timetable or a count of accidents cannot label the cause of a delay today.

## Public observations

[Indian Railways runs](https://huggingface.co/datasets/yadavsaurabh/indian-railways-runs) is an independent archive of whereismytrain.in running-status records. The card declares GPL-3.0. See the [notice and license](../training/NOTICE.md) and [per-file hashes and dates](../training/sources.json). The selected files were downloaded from the public dataset. Reproduction uses a pinned revision and refuses a hash mismatch. The sample favors long-distance trains, misses many local services and includes gaps during the pandemic. It cannot establish national accuracy.

| Selection | Count |
| --- | ---: |
| Train files | 92 |
| Input rows, 1 January 2020 through 1 September 2026 | 2,361,646 |
| Exact duplicates | 9,588 |
| Rows without a report, before filtering | 427,928 |
| Schedule rows retained, including missing events | 2,209,015 |
| Distinct station codes in retained rows | 444 |
| Accepted actual arrival delays | 1,536,562 |
| Accepted consecutive legs | 1,109,088 |
| Published train and station combinations with five or more arrivals | 1,816 |

The roughly 408 MiB input becomes a local indexed SQLite store of about 449 MiB. The deployment includes compact compressed summaries, a model and a small station lookup. Exact date queries fetch one bounded source file on demand. The provider's license and the rights for commercial reuse require separate review.

The cleaner preserves identifiers as strings. It drops exact duplicates, skips ambiguous sequence keys and parses dated local clocks relative to the origin day. Unreported events stay missing. Because the archive can floor early delays at zero, RailAI calculates signed delays and checks the nonnegative value against the supplied delay within one minute. Accepted delays are between −60 and 600 minutes. Departures require a departed flag and chronological clocks. A leg requires plausible distance, time, order and speed. Outlier removal can understate errors on severely disrupted services.

## Supplied files

The [inventory](results/inventory.json) covers 34 readable files totaling 224,519,789 bytes, including repeated packages. It records hashes, member names and available CSV profiles, missing values and duplicates. This is a structural inventory for binary formats. Unknown source rights are a reason to keep the original uploads private. Duplicate wrappers do not add independent evidence.

| Group | Use or exclusion |
| --- | --- |
| Core, cleaned starter, train details dated 2017, station archive (2), train JSON archive and pack 06 | Station name lookup for 418 matched codes. Legacy schedules and alternative identifiers can disagree with current routes. |
| Experiment, 2018–2024 | Separate historical experiment on 75,000 and 100,000 rows. Unverified generation and cause labels preclude passenger use. |
| Expanded delay history, route pack 05, pack 08 and packs 11–14 | Compared aggregate profiles. Packs 11 and 12 span February 2025 to February 2026. Calendar buckets can leak outcomes if reused as individual observations. 146,705 weekday totals matched, but 330,429 negative percentage fields invalidated that measure. |
| Pack 09 | 112,919 matching scheduled stop keys. Scheduled dwell cannot substitute for observed dwell. |
| Catalog 07, importer 10, download test | Schemas, code and packaging, with no new outcome evidence. No attached program was executed. |
| OSM formats, pack 03, Bhuvan bridges, IR track POIs, SOI and pack 04 | Geographic reference or duplicates. No verified delay outcomes. Archive headers or layer metadata were inspected, without mapping every feature. |
| ADSI | 93 summary rows. No event-level time and track location to justify a specific incident explanation. |
| Two notebooks and the initial joblib file | Static inspection only. No untrusted pickle deserialization or notebook execution. |
| archive (1).zip and SOI_metros.zip | Not present among readable files. Derivative summaries and SOI geography do not establish exact equivalence. |

Some older filenames listed in the specification were absent as standalone originals, including the earlier v5 bundle and weather spreadsheets. The supplied Berlin weather coordinates are unsuitable for India. See [comparison diagnostics](results/private_checks.json).

## Geography and weather

The [Geofabrik India boundary](https://download.geofabrik.de/asia/india/index.html) contained all 1,507 distinct summary coordinates tested. A bounding polygon cannot verify track alignment. Maps credit [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. For New Delhi, [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api) matched 3,363 of 3,368 scheduled arrival hours by IST for 2025, counting rows, including 307 with precipitation. Open-Meteo weather data requires attribution under CC BY 4.0 and applicable underlying source terms. [Join diagnostics](results/context.json) show coverage only. Realized weather is unavailable at advance prediction time.

## Rebuild on Linux with Python 3.12

Use a fresh environment and several GB of free disk space. From the repository root run the following. The original CSV files are fetched once. The preparation step refuses to overwrite a database. The final two commands regenerate the tracked model and history files, so work on a separate branch.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]" -r training/requirements.txt
python training/download.py research/trains
python training/prepare.py research/trains research/runs.sqlite
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python training/benchmark.py research/runs.sqlite
python training/history.py research/runs.sqlite
python -m pytest
```

To repeat the private checks, use a directory containing only the original trusted input files. The unchanged packaged station labels work without this step.

```bash
python training/audit.py ../attachments
python training/supplement.py ../attachments
curl -fL 'https://download.geofabrik.de/asia/india.poly' -o research/india.poly
curl -fL 'https://archive-api.open-meteo.com/v1/archive?latitude=28.64&longitude=77.22&start_date=2025-01-01&end_date=2025-12-31&hourly=temperature_2m,precipitation&timezone=Asia%2FKolkata' -o research/weather.json
python training/context.py ../attachments research/runs.sqlite research/india.poly research/weather.json
```

The SQLite table stops uses date for the origin date and sa, sd, aa, ad for scheduled arrival, scheduled departure, actual arrival and actual departure in minutes from that midnight. arr and dep are signed minutes of delay. usable marks eligible next-halt training pairs. Source refreshes, dependency versions, thread settings and hardware can affect reproducibility. Review the validation and calibration sets before replacing a model. Reserve a new future test period for future selection.
