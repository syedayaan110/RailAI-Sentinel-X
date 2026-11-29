# Benchmark methodology

The API computes a validation snapshot at runtime from a seeded, synthetic generator. It reports held-out median-model MAE, raw P10-P90 coverage and calibration-sample corrected interval coverage/width. Values can change if generator parameters, library versions or seeds change.

**Synthetic-only** means the dataset was generated from a simple hand-authored mathematical function plus random noise. No Indian Railways, passenger, train-running, station, signalling or sensor records are used. Metrics are software-experiment outputs, not real-world model performance claims.

The corridor module compares four policies on the same synthetic single-track request list. The Look-ahead policy uses exhaustive permutations for at most eight trains with a small fairness regularizer. The result is an illustration of policy trade-offs, not a dispatch recommendation. Priority and weighted-wait policies can increase freight or low-priority waiting times.
