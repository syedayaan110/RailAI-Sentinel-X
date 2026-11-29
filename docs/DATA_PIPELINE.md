# User dataset ingestion and training

## No source data is silently merged

The ZIP audit records every file, CRC status, file sizes, file path and processing status. CSV/TSV members are read in 50,000-row chunks. Only a member whose headers map to the documented labelled delay schema is eligible to provide supervised target rows. Other timetable, station, image or document members remain visible in the manifest and are not assumed to be labelled delay observations.

Structured formats that are not parsed by this version (Parquet, JSON, JSONL, Excel, Feather and ORC) cause training to stop. This is deliberate: a pipeline should not claim it used every dataset when it skipped a format.

## Label semantics

The initial target is `Historical Delay (min)`. Negative delays are retained because early arrivals can be meaningful. Missing or non-numeric targets cannot participate in supervised regression; they are counted explicitly. Negative distances are treated as missing and imputed from the training data's median. Duplicate rows are not dropped or compressed.

## Fit/calibration accounting

All valid numeric-target rows are split into a model-fit partition and a calibration partition. The P10/P50/P90 models use the fit partition. The calibration partition measures held-out errors and supplies the conformal interval correction. The manifest proves that every valid target row was assigned to exactly one of those partitions.

## Chronology and leakage

This first version uses a seeded random split and keeps exact duplicate records together. It does not claim chronological validation because the documented seven-column schema does not include a reliable event timestamp. Before deployment claims, a real timestamp and route/service identifiers should be mapped and a chronological, route-held-out evaluation should be added.

## Data privacy and reproducibility

The original archive is not modified. Its SHA-256, every member CRC and the row-accounting summary are stored in the report. The raw archive is not committed to the public source repository. Keep confidential, personal or licensed data in private storage. Do not publish model artifacts from restricted data without checking the source terms.
