# Model card

## Next scheduled arrival · passenger model 7.0.0

LightGBM fits the change from previous departure delay to next arrival delay, using 75 trees with up to 15 leaves. The other inputs are scheduled segment duration, distance, scheduled departure hour IST, weekday and month at origin. The runtime adds the estimated change to the known departure delay. [Evaluation and baselines](BENCHMARKS.md) and [source limitations](DATASETS.md) apply.

The live adapter requires a fresh running service, no listed exception, a reported departure, feasible times and distances and a future estimate. It can abstain. The direct API accepts a hypothetical leg without asserting that it occurred. The same interval width is used across trains, so conditional coverage can differ. Performance is unverified for new schedules, high disruptions, short-distance services outside the sample and live provider definitions. This estimate is separate from the provider's next arrival and the [online correction](TRACKER.md).

Do not infer accident risk, causes, exact platform or safety decisions from these outputs. Compare incoming service-level residuals over time before replacing the model. Revert the application and bundle together if regression tests fail.

## Research lab models

## Intended use

Educational exploration of uncertainty-aware delay estimation, input-range checks, sensor-fusion logic, synthetic corridor scheduling and drift-monitoring concepts.

## Prediction model

The synthetic fallback uses three HistGradientBoostingRegressor estimators for the 10th, 50th and 90th percentiles of a deterministic synthetic delay target. The synthetic benchmark is not evidence of real railway accuracy.

The optional user-data trainer creates the same quantile outputs from supported labelled CSV/TSV rows. It fits on a dedicated fit partition, estimates the interval correction on a separate calibration partition, and reports final metrics on an untouched test partition. Exact duplicate observations are grouped into a single partition.

## Training data

- Synthetic fallback: generated in memory from seeded mathematical rules.
- User-data model: only present after an authorized training run from a documented, labelled archive. The private lab archive and its fitted model are excluded from the public repository. The passenger model is bundled separately.

## Separate camera model

The Camera AI tab loads TensorFlow.js and COCO-SSD MobileNet V2 in the browser. It detects general COCO object classes from camera frames. This model is independent from the delay estimator and its outputs do not train or feed ETA prediction.

## Limitations

The synthetic generator is not a validated simulator of Indian Railways. A user-data model is only as valid as its target definition, feature timing, data rights, quality and evaluation split. The default split is group-aware but not chronological or route-held-out. Quantile calibration on one dataset does not guarantee coverage after real-world distribution shift.

The risk score is a heuristic review-priority indicator, not an accident probability. COCO-SSD is not a rail hazard detector and is not validated for broken rails, signals, track defects, stones or all obstacles. GPS and WebXR depth checks are device capabilities, not certified railway telemetry.
