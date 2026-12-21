# Contributing and reporting issues

[Project overview](README.md)

Please open an issue describing the behavior, expected result, environment and minimal reproduction before proposing a substantial change. Use fictional data and redact credentials, private paths, logs and personal information.

- Reproduce synthetic results using the [benchmark guide](docs/BENCHMARKS.md).
- Run the Python tests using the [quickstart](docs/QUICKSTART.md).
- Do not publish private datasets or claim operational validation from synthetic results. Follow the [safety boundaries](docs/SAFETY_AND_VALIDATION.md).
- Keep changes focused; explain what you tested and what is still unverified.

These guidelines describe issue reporting and review. They do not grant a new software license or change existing rights.

## Passenger release checks

Read [dataset attribution](training/NOTICE.md) and [privacy](docs/PRIVACY.md). Keep keys, signing material, raw journeys and private data out of source control. Run Python tests and Node onboard tests as described in the README. Use synthetic fixtures for provider tests and label them clearly. Document any changes to feature units, forecast cutoffs or archive definitions. Check the preview and API responses before changing production.
