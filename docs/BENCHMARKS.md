# Benchmark methodology

## Synthetic demo benchmark

The API benchmark endpoint computes a validation snapshot at runtime from a seeded synthetic generator. It reports held-out metrics for the synthetic median model and interval coverage/calibration diagnostics. Values can change if generator parameters, library versions or seeds change.

Synthetic-only means observations were generated from simple hand-authored mathematical rules plus random noise. No Indian Railways passenger, train-running, station, signalling or sensor records are used. These metrics are software-experiment outputs, not real-world railway performance claims.

## User-data training report

When the private archive trainer is run successfully, it reports a separate fit/calibration/test accounting summary. The quantile estimators are fitted on fit rows; the conformal correction is estimated on calibration rows; final P50 MAE/RMSE/R² and corrected interval coverage are measured on the untouched test rows. The test partition is not used to fit the estimator or calibration correction.

The trainer keeps exact duplicate feature/target groups together across partitions. The default split is 65% fit, 20% calibration and 15% test, subject to group allocation and row count.

## Corridor experiment

The corridor module compares simplified policies on the same synthetic single-track request list. The Look-ahead policy uses exhaustive permutations for at most eight trains with a small fairness regularizer. The result illustrates policy trade-offs, not a dispatch recommendation. The model omits signalling, block sections, route conflicts, platform capacity, crew and rolling-stock constraints and operational dispatch procedures.

## Interpretation

Never compare synthetic benchmark values with real-world service accuracy. Any claim about railway operations would require licensed real observations, a valid prediction-time feature contract, chronological and route-held-out tests, subgroup analysis, drift monitoring and independent domain validation.
