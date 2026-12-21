# Vercel deployment register

This page records the production snapshots retained for the project. The permanent project domain is the canonical entry point; version-specific links are useful for release comparison and rollback reference.

## Recommended live demo

[Launch RailAI Sentinel X](https://railai-sentinel-c53ydfbct-ayaan-hasan.vercel.app/) — homepage and /api/health returned HTTP 200 on 21 December 2026. The API reports synthetic-demo mode. Full feature testing and production alias mapping are not established for this snapshot.

## Production versions

| Release | State | Direct deployment | Vercel deployment ID | Release note |
|---|---|---|---|---|
| Latest production snapshot | READY (UI 200; API health 404) | [Open latest UI](https://railai-sentinel-qgdpuz7yq-ayaan-hasan.vercel.app) | dpl_EyoogDE7pM67utcSYToStzP9xqCT | Current production alias; backend not verified |
| Superseded snapshot | READY (API health 404) | [Open snapshot](https://railai-sentinel-5j0q9nud2-ayaan-hasan.vercel.app) | dpl_CGok55dJFegbaeJG1jc1gJa7N4Wr | Superseded production build |
| **V6.3 update** | READY | [Open previous backend build](https://railai-sentinel-5tdvelatq-ayaan-hasan.vercel.app) | dpl_7jSTTJGXAC1YHyikzWBnEd9cboUK | Fixes the default ETA input and reports baseline errors and corrected validation coverage |
| V6.3 — original | READY | [Open V6.3](https://railai-sentinel-7idfwj0e4-ayaan-hasan.vercel.app) | dpl_Bt2MaKiYgbMmWmDRtgvVKYEqBYPL | Compact tabbed layout, Camera AI and photo gallery |
| **V6.2 — previous** | READY | [Open V6.2](https://railai-sentinel-8gk0h2aur-ayaan-hasan.vercel.app) | dpl_VHWGCYcjACtDqfbvvUB7NvnToQ37 | Indian Railways visual refresh and private archive training pipeline |
| **V6.1 — earlier** | READY | [Open V6.1](https://railai-sentinel-frp0v8tda-ayaan-hasan.vercel.app) | dpl_HbYo82SCNqLAsoDVi84XPwSeVjvt | Original compact modular research lab |

## Canonical project domains

- [Permanent production domain](https://railai-sentinel-x.vercel.app) — points to the latest production snapshot.
- [Team project alias](https://railai-sentinel-x-ayaan-hasan.vercel.app) — serves the V6.3 update.

## Build settings

Use the FastAPI framework preset with `app.py` as the entry point. A static-only build can serve the gallery while returning 404 for the API. Check [health](https://railai-sentinel-x.vercel.app/api/health), [model status](https://railai-sentinel-x.vercel.app/api/model/status) and [benchmark metrics](https://railai-sentinel-x.vercel.app/api/benchmarks) before switching traffic.

## Verification

The permanent domain and latest snapshot returned HTTP 200 for the homepage on 21 December 2026. Production `/api/health` returned 404; the previous V6.3 update snapshot returned HTTP 200 with synthetic-demo status. No source commit mapping was exposed for the two newest deployments. A READY build is not proof of functional API routes.

## Inspector links

- [Latest deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/EyoogDE7pM67utcSYToStzP9xqCT)
- [Superseded deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/CGok55dJFegbaeJG1jc1gJa7N4Wr)

- [13 December update](https://vercel.com/ayaan-hasan/railai-sentinel-x/7jSTTJGXAC1YHyikzWBnEd9cboUK)
- [Original V6.3 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/Bt2MaKiYgbMmWmDRtgvVKYEqBYPL)
- [V6.2 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/VHWGCYcjACtDqfbvvUB7NvnToQ37)
- [V6.1 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/HbYo82SCNqLAsoDVi84XPwSeVjvt)

## Release mapping

- The 13 December 2026 update uses the [tested application code](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/136fd87b941f5f58f3530a2346f0d69f576fdf8b). The deployment pins the same NumPy and scikit-learn versions as the [five-run comparison](BENCHMARKS.md#reproduce-the-comparison). The [live metrics](https://railai-sentinel-x.vercel.app/api/benchmarks) use the single default seed 2026. The README reports the mean of five seeds.

- V6.3 UI changes are in [commit 9ce0a56](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/9ce0a56ef40b039b722cea6abfaaf24571782aeb). Vercel configuration was then corrected in [commit 020e60c](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/020e60c6eb9f7ae9c36cbbf2ccbaa69e7c2d01da), the source of the original V6.3 build.
- V6.2 snapshot source commit: [cd0caf1](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/cd0caf136c540f4555f458778bbd38df82a63b3e).
- V6.1 was the earlier production snapshot. Its Vercel deployment record does not expose a Git commit SHA in the project metadata.

Only successful READY snapshots are listed above. Failed or superseded build attempts are not advertised as demos. The deployment register should be updated whenever a new production release is promoted.
