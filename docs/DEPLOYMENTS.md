# Vercel deployment register

## Passenger update · 30 December 2026

[Version 7.0.1](https://github.com/syedayaan110/RailAI-Sentinel-X/tree/99b5397e01756806b9a548c467867453233195c4) uses private Vercel Blob snapshots on the [public tracker](https://railai-sentinel-x.vercel.app/). Separate [storage checks](https://railai-sentinel-x.vercel.app/api/live/storage) returned `private-blob` and `verified: true`. The [live configuration](https://railai-sentinel-x.vercel.app/api/live/config) reported a configured provider and 300-second refresh interval. These checks consume no live train quota. Research uploads remain off. The [Android preview](../mobile/android/README.md) installs alongside 7.0.

For a rollback, check the [store selection and quota rules](TRACKER.md#storage-and-budget) before resuming traffic. An older version that lacks snapshot support can start with empty counters.

## Passenger release · 21 December 2026

Use [the permanent domain](https://railai-sentinel-x.vercel.app/) for the latest build. The first 7.0 production snapshot is pinned below for comparison. The previous functioning lab snapshot was left intact.

| Build | Commit | Deployment |
| --- | --- | --- |
| Feature preview | b82e9c0 | [dpl_ESfzV4idBEtgd3NKJVY1HHqwyexC](https://railai-sentinel-kjec9dn2v-ayaan-hasan.vercel.app/) |
| RailRadar preview | b82e9c0 | [dpl_2mcdtxTYYZ9Eb3emuWdtixDjdubn](https://railai-sentinel-b0ljq6yh6-ayaan-hasan.vercel.app/) |
| 7.0 production | bba6758 | [dpl_79wfuHvn9iiniAFpFvQPy92ZR451](https://railai-sentinel-1ab2rzvcs-ayaan-hasan.vercel.app/) |

The provider-enabled preview and production returned a fresh RailRadar report for 12625 Kerala Express, route geometry, map marker and separate LightGBM inference for CBE to TUP. The server returned the expected model, NDLS station records, LAR history, the APK with matching SHA-256 and the API schema. A clean installation and the [GitHub merge checks](https://github.com/syedayaan110/RailAI-Sentinel-X/actions/runs/50840594945) passed. The first homepage request during cutover still saw the prior lab. Repeat visits after alias propagation returned the passenger tracker.

The project uses the FastAPI preset. A static-only build can pass a homepage check while API routes fail. Check [/api/v7/model](https://railai-sentinel-x.vercel.app/api/v7/model), [/api/live/config](https://railai-sentinel-x.vercel.app/api/live/config), [a history query](https://railai-sentinel-x.vercel.app/api/v7/history?train=12002&station=LAR) and the live form. The environment field in /api/health describes the lab. The next_halt field describes the passenger model.

Keep provider credentials in the Vercel environment. A deployment preview without its own key cannot look up live reports. The initial 7.0 deployment used temporary instance storage with research uploads off. No 24-hour availability commitment or durable shared learning is implied. Revert to a previously verified deployment through Vercel if the live API or static assets regress. Recheck secrets, cache state and schema compatibility before switching.

## Previous lab releases


[Open the archived lab](https://railai-sentinel-c53ydfbct-ayaan-hasan.vercel.app/) — homepage and /api/health returned HTTP 200 on 21 December 2026. The API reports synthetic-demo mode. Full feature testing and production alias mapping are not established for this snapshot.

### Archived versions

| Release | State | Direct deployment | Vercel deployment ID | Release note |
|---|---|---|---|---|
| Earlier static snapshot | READY (UI 200; API health 404) | [Open former UI](https://railai-sentinel-qgdpuz7yq-ayaan-hasan.vercel.app) | dpl_EyoogDE7pM67utcSYToStzP9xqCT | Former production alias; backend not verified |
| Superseded snapshot | READY (API health 404) | [Open snapshot](https://railai-sentinel-5j0q9nud2-ayaan-hasan.vercel.app) | dpl_CGok55dJFegbaeJG1jc1gJa7N4Wr | Superseded production build |
| **V6.3 update** | READY | [Open previous backend build](https://railai-sentinel-5tdvelatq-ayaan-hasan.vercel.app) | dpl_7jSTTJGXAC1YHyikzWBnEd9cboUK | Fixes the default ETA input and reports baseline errors and corrected validation coverage |
| V6.3 — original | READY | [Open V6.3](https://railai-sentinel-7idfwj0e4-ayaan-hasan.vercel.app) | dpl_Bt2MaKiYgbMmWmDRtgvVKYEqBYPL | Compact tabbed layout, Camera AI and photo gallery |
| **V6.2 — previous** | READY | [Open V6.2](https://railai-sentinel-8gk0h2aur-ayaan-hasan.vercel.app) | dpl_VHWGCYcjACtDqfbvvUB7NvnToQ37 | Indian Railways visual refresh and private archive training pipeline |
| **V6.1 — earlier** | READY | [Open V6.1](https://railai-sentinel-frp0v8tda-ayaan-hasan.vercel.app) | dpl_HbYo82SCNqLAsoDVi84XPwSeVjvt | Original compact modular research lab |

## Earlier inspector links

- [Earlier deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/EyoogDE7pM67utcSYToStzP9xqCT)
- [Superseded deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/CGok55dJFegbaeJG1jc1gJa7N4Wr)

- [13 December update](https://vercel.com/ayaan-hasan/railai-sentinel-x/7jSTTJGXAC1YHyikzWBnEd9cboUK)
- [Original V6.3 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/Bt2MaKiYgbMmWmDRtgvVKYEqBYPL)
- [V6.2 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/VHWGCYcjACtDqfbvvUB7NvnToQ37)
- [V6.1 deployment inspector](https://vercel.com/ayaan-hasan/railai-sentinel-x/HbYo82SCNqLAsoDVi84XPwSeVjvt)

## Release mapping

- The 13 December 2026 update uses the [tested application code](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/136fd87b941f5f58f3530a2346f0d69f576fdf8b). The deployment pins the same NumPy and scikit-learn versions as the [five-run comparison](BENCHMARKS.md#reproduce-the-comparison). The [live metrics](https://railai-sentinel-x.vercel.app/api/benchmarks) use the single default seed 2026. The original README reported the mean of five seeds.

- V6.3 UI changes are in [commit 9ce0a56](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/9ce0a56ef40b039b722cea6abfaaf24571782aeb). Vercel configuration was then corrected in [commit 020e60c](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/020e60c6eb9f7ae9c36cbbf2ccbaa69e7c2d01da), the source of the original V6.3 build.
- V6.2 snapshot source commit: [cd0caf1](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/cd0caf136c540f4555f458778bbd38df82a63b3e).
- V6.1 was the earlier production snapshot. Its Vercel deployment record does not expose a Git commit SHA in the project metadata.

Only successful READY snapshots are listed above. Failed or superseded build attempts are not advertised as demos. The deployment register should be updated whenever a new production release is promoted.
