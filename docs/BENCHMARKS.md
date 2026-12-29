# Benchmark methodology

## Passenger forecast · 7.0

The target is next scheduled arrival delay, in minutes, given a reported previous departure. Split by origin date to keep each journey together. Ten of 92 train numbers were withheld from all fitting, selection and calibration. The split used 616,607 examples before 2025, 161,730 validation legs from January through September 2025, 59,049 calibration legs from October through December and 185,240 test legs in 2026. Older rows from withheld trains were unused. The training sample includes correlated journeys. An unseen train can use a familiar route.

| Method | Validation MAE | Test MAE, minutes |
| --- | ---: | ---: |
| Training median | — | 39.0977 |
| Departure delay | — | 9.3151 |
| Linear | 7.7103 | 7.9674 |
| Ridge | 7.7103 | 7.9674 |
| Histogram gradient boosting | 6.3394 | 6.7003 |
| LightGBM | 6.3196 | 6.6767 |
| CatBoost | 7.0071 | 7.3092 |
| XGBoost | 6.0669 | 6.4926 |
| Random forest, 80,000 training rows | 6.4764 | 6.9332 |
| Gradient boosting, 80,000 training rows | 6.8597 | 7.1931 |

LightGBM won among the four designated candidates for the compact serving format. XGBoost was more accurate offline and deserves a separate export and parity check in a future release. No test rows determined the parameters. LightGBM test median absolute error was 3.9247 minutes, RMSE 12.1609, 90th percentile absolute error 14.6566, 95th percentile 21.4684 and R² 0.9722. A fixed calibration radius of 9.506 minutes covered 80.09% of the test set. Unseen-train MAE was 7.2574. Whether a train would recover, stay similar or lose at least five minutes was classified correctly 64.25% of the time. Macro F1 was 0.516. Recall for the time-loss class was only 7.27%, so do not rely on the absence of a warning.

Using pre-2026 platform frequencies with at least 20 reports, the top platform matched 88.89% of 243,932 available 2026 labels. The top three covered 98.52%. Mean top share was 91.57%, suggesting overconfidence. Missing and changed platforms limit the comparison. These are frequencies, not a confirmed platform feed.

At 1, 3 and 5 minutes into completed scheduled station halts, a median conditioned on lasting longer had MAE 1.851 minutes against 2.030 for the unconditional median. The 488,484 test points may include the same stop more than once. They exclude censored and unscheduled stops. The empirical central interval covered 89.03% with discrete minute labels. No field precision or recall for phone halt detection was measured.

### Earlier estimates and uploaded comparisons

The original 75,000-row result of 42.65 minutes and 42.63% cause accuracy could not be reproduced. Exact prior preprocessing, sample and split were unavailable. The independent test fit the first 75,000 experimental rows before 2024 and evaluated the remaining dates, 64,162 fit and 10,838 test. Median MAE was 52.21, histogram boosting MAE 48.30 and cause accuracy 30.24%. Using all 100,000 rows gave MAE 48.17 and cause accuracy 30.54%. These journey targets differ from next-stop prediction. No cause classifier was deployed. Predicting a later period's mean delay on 25,046 held-out aggregate keys gave ridge MAE 14.02 against a previous-mean baseline of 14.48.

[Full model results](results/runs.json) · [Halt and platform evaluation](results/halts.json) · [Private comparisons](results/private_checks.json) · [Reproduction](DATASETS.md)

## Earlier lab results

## Synthetic demo benchmark

The API benchmark endpoint computes a validation snapshot at runtime from a seeded synthetic generator. It reports held-out metrics for the synthetic median model and interval coverage/calibration diagnostics. Values can change if generator parameters, library versions or seeds change.

Synthetic-only means observations were generated from simple hand-authored mathematical rules plus random noise. No Indian Railways passenger, train-running, station, signalling or sensor records are used. These metrics are software-experiment outputs, not real-world railway performance claims.

## Reproduce the comparison

Use a fresh Python 3.12 environment in the repository root. The [recorded run](results/synthetic.json) used Python 3.12.16, NumPy 2.3.5 and scikit-learn 1.8.0.

```bash
python -m pip install -e ".[dev]" "numpy==2.3.5" "scikit-learn==1.8.0"
python scripts/benchmark_synthetic.py
python -m pytest tests/test_demo_evaluation.py
```

[The script](../scripts/benchmark_synthetic.py) always uses synthetic data. Each seed regenerates 5,200 journeys and changes the split. All three predictors use the same 3,120 fitting rows. A separate 1,300 rows determine the interval correction. The remaining 780 rows measure error and coverage. The table gives each run equal weight.

| Seed | Constant MAE | Linear MAE | Boosted MAE | Raw coverage | Corrected coverage | Mean corrected width |
|---|---:|---:|---:|---:|---:|---:|
| 2026 | 9.83 | 4.30 | 4.42 | 72.9% | 78.8% | 14.49 |
| 2027 | 9.58 | 4.32 | 4.43 | 71.4% | 81.5% | 15.10 |
| 2028 | 8.94 | 4.20 | 4.33 | 72.7% | 81.7% | 14.58 |
| 2029 | 9.64 | 4.24 | 4.41 | 72.8% | 79.7% | 14.48 |
| 2030 | 9.98 | 4.41 | 4.60 | 70.8% | 80.9% | 14.97 |
| **Mean** | **9.60** | **4.29** | **4.44** | **72.1%** | **80.5%** | **14.72** |

Errors and widths are in minutes. MAE is the mean absolute error. RMSE gives larger misses more weight. The constant predictor always returns the training median. Ordinary least squares uses all eight inputs. The boosted point estimate comes from the 50th percentile model.

### What the comparison changes

- **Point estimates.** Linear regression had the lowest MAE on all five splits. Many terms in the [generator](../src/sentinelx/data.py) are linear, which makes this baseline particularly competitive.
- **Uncertainty.** The original 10th and 90th percentile models missed more targets than intended. The correction expands their interval using errors on the calibration partition. Corrected coverage measures the resulting bounds on validation rows, including the ordering and clipping used by the application.
- **Limits.** Average coverage can conceal a weak subgroup. These runs share the same generator and cannot establish how well predictions transfer to real journeys. A useful next comparison would calibrate intervals around the linear baseline too.

The [regression test](../tests/test_demo_evaluation.py) reconstructs the split, checks point errors independently and compares reported coverage with individual predictions.

## User-data training report

When the private archive trainer is run successfully, it reports a separate fit/calibration/test accounting summary. The quantile estimators are fitted on fit rows; the conformal correction is estimated on calibration rows; final P50 MAE/RMSE/R² and corrected interval coverage are measured on the untouched test rows. The test partition is not used to fit the estimator or calibration correction.

The trainer keeps exact duplicate feature/target groups together across partitions. The default split is 65% fit, 20% calibration and 15% test, subject to group allocation and row count.

## Corridor experiment

The corridor module compares simplified policies on the same synthetic single-track request list. The Look-ahead policy uses exhaustive permutations for at most eight trains with a small fairness regularizer. The result illustrates policy trade-offs, not a dispatch recommendation. The model omits signalling, block sections, route conflicts, platform capacity, crew and rolling-stock constraints and operational dispatch procedures.

## Interpretation

Never compare synthetic benchmark values with real-world service accuracy. Any claim about railway operations would require licensed real observations, a valid prediction-time feature contract, chronological and route-held-out tests, subgroup analysis, drift monitoring and independent domain validation.

## Reliability and performance checks · 29 December 2026

The [first reliability pass](https://github.com/syedayaan110/RailAI-Sentinel-X/pull/5) added archive validation, stale-request handling and GPS interval tests. The comparisons below use [that merged build](https://github.com/syedayaan110/RailAI-Sentinel-X/commit/16cae5bde2c8e467e67c224482fb424dfbe2b394) as the baseline.

### Local performance

The same FastAPI application ran in process with a synthetic CSV containing 15,000 other-station visits and 31 matching visits. After one warm-up, the test alternated pages 1 and 2 for 120 requests in batches of eight. Every response had 31 total visits, a median delay of six minutes and the expected page size.

| Local measure | Before | After |
| --- | ---: | ---: |
| Time for 120 warm requests | 13.679 s | 0.459 s |
| Median per request | 767.97 ms | 12.91 ms |
| 95th percentile per request | 1,263.64 ms | 28.30 ms |
| First CSV selection in a separate single-thread run | 76.39 ms | 75.51 ms |
| Median SQLite transaction with 10,000 unexpired rows | 0.93 ms | 0.21 ms |
| Python tests | 76 | 103 |
| Tracker tests | 12 | 14 |
| Python coverage including branches, rounded | 87% | 93% |

Only the last public selection is cached. A different train, station, date range or file causes a fresh selection. The first lookup still parses the CSV. The measurements exclude public network latency and do not predict live server response times. A separate concurrency test with eight workers preserved all 256 transaction increments. The expiry index targets cleanup, and matching dated trip keys now require one write.

The tracker suite models a 54 km ride at 15 m/s for 3,600 seconds, a sensor returning mid-interval and late results arriving out of order. It verifies a bounded 120-sample display history. These scripted fixes still need field validation with real phone sensors.

### Additional prediction comparisons

Run `python -m training.benchmark --archive` from the installed project root. The small diagnostic matches previous departure and next arrival by train and origin day using the bundled recent records. It excludes missing timestamps, reversed station order and impossible event order.

| Rule on 5,767 matched pairs | Mean absolute error |
| --- | ---: |
| Carry departure delay forward | 9.1448 min |
| Subtract five minutes, with zero as the minimum | 9.2256 min |
| Halve departure delay | 22.8350 min |
| Assume an on-time arrival | 45.4134 min |

Carrying the delay forward performed best among these four rules. This recent-record subset has no exact segment distance for replaying the six-feature estimator. It is separate from the full 185,240-row test above. The deployed weights and published model score are unchanged.

Training now checks for missing values, duplicate visits, invalid dates and empty cohorts before fitting. Tests cover held-out trains and the boundaries between training, validation, calibration and test periods. The runtime checks all tree nodes and the saved reference predictions. A failed bundle refresh keeps the previous archive intact. The [existing workflow](../.github/workflows/ci.yml) verifies the release APK, builds a disposable test APK, runs the archive comparison and checks Python coverage against a 90% minimum.
