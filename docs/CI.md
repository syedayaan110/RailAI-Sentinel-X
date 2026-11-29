# Continuous integration

The V6.1 workflow compiles the FastAPI application and test suite, installs the project with development dependencies, and runs pytest on Python 3.12 and 3.14.

## Reproduce locally

```bash
python -m pip install -e ".[dev]"
python -m compileall -q app.py src tests
python -m pytest
```

A green CI run only verifies the automated checks on the tested interpreter matrix. It does not certify railway suitability or validate performance on real railway data.