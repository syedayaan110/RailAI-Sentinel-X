# Release provenance and history

## 7.0.1 validation

[Android preview and checksum](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/tag/v7.0.1-preview1) · [Release jobs](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/52634668173) · [Storage health](https://railai-sentinel-x.vercel.app/api/live/storage)

The [expanded experiment](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/52633976930) used 128 services, including 36 additional services from the same [archive revision](../training/NOTICE.md). This expands the evaluation sample. The tracker still serves its original 92-service history.

The experimental model learned delay changes from 1,346,803 pairs before 3 July 2026. The test includes 58,972 pairs from 127 services from 3 July through 31 August. The newest day was excluded to avoid partial journeys. The comparison uses the same test rows for all three methods.

| Method | Mean absolute error in minutes | 90th percentile absolute error |
|---|---:|---:|
| Carry departure delay forward | 8.4806 | 21.0000 |
| Current model | 6.1264 | 13.6236 |
| Experimental model | 5.9798 | 13.3125 |

The difference is about nine seconds per stop on average. This sample alone does not justify replacing the published estimator. Check different seasons and new routes before promotion. Among 80,210 reported platforms with earlier service and station history, the most frequent earlier platform matched 88.13%. The top three contained the reported platform 99.18% of the time. These are retrospective scores for recorded platforms only. Check station announcements when travelling.

[Machine-readable results](results/expanded-7.0.1.json) · [Evaluation code](../training/revalidate.py)

## 7.0.0 passenger release

[Live tracker](https://railai-sentinel-x.vercel.app/) · [GitHub release and Android preview](https://github.com/syedayaan110/RailAI-Sentinel-X/releases/tag/v7.0.0) · [Changelog](../CHANGELOG.md)

The passenger tracker combines RailRadar reports, an archive of 92 selected services and a next-stop model. The native Android package is a preview. For the exact evidence behind the release, see the [review guide](REVIEWER_GUIDE.md).

Version 7.0 adds a passenger tracker and a new Android preview to the original research project. The model uses [archived journeys collected by yadavsaurabh](../training/NOTICE.md). The [deployment history](DEPLOYMENTS.md) links each build to its source and test runs.

### Public checks on 29 December 2026

- [Health](https://railai-sentinel-x.vercel.app/api/health) reported 7.0.0. Its `synthetic-demo` environment describes the lab. The [passenger model](https://railai-sentinel-x.vercel.app/api/v7/model) reported a separate archive of 92 selected trains.
- The [12002 history response](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR) matched the [Lalitpur example](BEGINNER_GUIDE.md#explore-past-journeys). This check used the archive and made no live train request.
- The APK served by the website, the repository copy and the GitHub release matched the [published SHA-256](../mobile/android/README.md). Each copy contained 33,327 bytes. This verifies the download. GPS and background tracking still need a physical phone test.

## V5 archive

The V5 repository state is preserved on the v5-archive branch and in Git history. It is not the active implementation.

## V6.1 — compact research lab

V6.1 is the modular reconstruction of the research/demo app with the compact tabbed ETA, sensor-fusion, corridor, drift and benchmark interface. An earlier successful Vercel snapshot is retained in the [deployment register](DEPLOYMENTS.md).

The reconstructed implementation is not claimed to be a byte-for-byte recovery of an incomplete earlier Git bundle.

## V6.2 — data pipeline and Indian Railways visual refresh

V6.2 hardened the ZIP inventory and nested-archive workflow, added duplicate-aware fit/calibration/test partitioning, improved data manifests and held-out evaluation, and introduced the expanded Indian Railways visual refresh. The private training workflow is manual and does not publish source data by default.

## V6.3 — compact UI and browser vision refresh

V6.3 returns the frontend to the compact tabbed lab layout, keeps the railway gallery in a horizontal strip, adds a dedicated Camera AI tab and separates the device hub. Camera inference is browser-local TensorFlow.js + COCO-SSD; it is not a railway safety detector. The backend and user-data training implementation remain on the V6.2 Python package line.

## Production domain and archived lab snapshots

- Permanent project domain: https://railai-sentinel-x.vercel.app
- Archived V6.3 update from 13 December 2026 — https://railai-sentinel-5tdvelatq-ayaan-hasan.vercel.app
- Original V6.3 build — https://railai-sentinel-7idfwj0e4-ayaan-hasan.vercel.app
- V6.2 historical deployment: https://railai-sentinel-8gk0h2aur-ayaan-hasan.vercel.app
- V6.1 historical deployment: https://railai-sentinel-frp0v8tda-ayaan-hasan.vercel.app

See [DEPLOYMENTS.md](DEPLOYMENTS.md) for Vercel IDs, inspector links and READY status.
