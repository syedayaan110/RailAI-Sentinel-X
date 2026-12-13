# Benchmark methodology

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
