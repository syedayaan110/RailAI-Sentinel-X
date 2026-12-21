# User dataset ingestion and training

For the production passenger model, see [sources and reproduction](DATASETS.md), [archive interpretation](HISTORICAL_ANALYSIS.md) and [results](BENCHMARKS.md). The workflow below is the separate private training path for the research lab.

## 1. Archive inventory and safety

The ZIP audit inventories members, checks archive CRCs, records compressed/uncompressed sizes and source paths, and emits a manifest. Nested archives are expanded by the private Kaggle workflow before the combined input archive is inspected. Unsafe paths and excessive archive nesting are rejected.

CSV/TSV members are read in bounded chunks. Supported labelled files are identified through documented header aliases. Unsupported structured formats such as Parquet, JSON, JSONL, Excel, Feather and ORC are not silently treated as training data; they are recorded or cause training to stop.

## 2. Label semantics

The initial supervised target is Historical Delay (min), mapped to delay_min. Negative delay values are retained because early arrivals can be meaningful. Missing or non-numeric targets are counted and excluded from supervised fitting. Timetables, station lists and reference tables are not assumed to contain observed delay labels.

The currently documented feature fields are distance, weather, day, time of day, train type and route congestion. If a source file does not match the supported schema, the pipeline fails closed rather than guessing which column is the target.

## 3. Row accounting and duplicate handling

All valid numeric-target rows are accounted for across three disjoint partitions. Exact duplicate feature/target rows are assigned to the same group so duplicate copies cannot leak across the fit, calibration and test sets. Duplicate observations are preserved; the pipeline does not silently deduplicate the source.

## 4. Fit, calibration and untouched test partitions

The default fractions are 65% fit, 20% calibration and 15% untouched test. The calibration fraction is configurable within the range enforced by the trainer. GroupShuffleSplit is used to keep exact duplicate groups together.

- **Fit partition:** trains the P10, P50 and P90 HistGradientBoostingRegressor models and fits preprocessing metadata.
- **Calibration partition:** estimates the conformal correction for the lower and upper quantile interval.
- **Test partition:** remains untouched until final evaluation. MAE, RMSE, R², raw interval coverage and corrected interval coverage/width are reported on this holdout.

The manifest records fit, calibration, test, excluded-target and total-row accounting. The split is seeded and group-aware, but it is not chronological or route-held-out because the documented seven-column schema has no reliable event timestamp or route/service identifier. The pipeline does not claim time-based generalization.

## 5. Outputs

- reports/dataset_manifest.json — member inventory, CRC status, archive SHA-256, source columns, parsed rows and row accounting.
- reports/training_metrics.json — P50 point metrics and raw/corrected interval metrics on the untouched test partition, with separate calibration diagnostics.
- models/railai_delay_v6_2.joblib — quantile estimators, feature metadata, dataset hash and calibration correction.

## 6. Privacy and reproducibility

The original archive is not modified. Raw archives are not committed to this public repository. The Kaggle workflow keeps source data, model artifacts and detailed reports on the runner by default; only a short metrics summary is written to the Actions summary. Publishing a model artifact is an explicit opt-in and must only be used after checking the dataset's license, privacy and redistribution terms.
