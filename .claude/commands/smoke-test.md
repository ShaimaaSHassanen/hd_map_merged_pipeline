---
description: Run the full smoke-test suite to verify the foundation is intact (data layer + pipeline + exports).
---

Run the foundation smoke tests in order. Stop at the first failure and report.

```bash
# 1. Imports work
python -c "import core, loaders, data; print('ok')"

# 2. Unit tests
pytest tests/ -q

# 3. Data layer smoke (3DHD)
python scripts/prepare_dataset.py --config configs/dataset/3dhd_cityscenes.yaml --limit 3

# 4. End-to-end pipeline runner with identity-stub branches
pytest tests/pipeline/test_runner_smoke.py -v
```

If $ARGUMENTS contains a section name (e.g. "io", "branches"), restrict the unit-test run to that subdirectory.
