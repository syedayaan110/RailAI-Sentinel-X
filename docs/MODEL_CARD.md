# Model card

## Intended use
Educational exploration of uncertainty-aware delay estimation, input-range guards and synthetic scheduling/drift experiments.

## Model
Three `HistGradientBoostingRegressor` models estimate the 10th, 50th and 90th percentiles of a deterministic synthetic delay target. A held-out calibration split applies a symmetric conformal correction to the outer quantiles.

## Training data
Generated in memory from seeded mathematical rules. No real rail operations data is included.

## Limitations
The generator is not a validated simulator of Indian Railways. The model does not consume live position, schedule, route, weather or railway sensor feeds. Quantile calibration on synthetic data does not guarantee coverage after real-world distribution shift. The risk score is a heuristic review-priority indicator, not an accident probability. Out-of-range checks are transparent guards, not a full OOD detector.
